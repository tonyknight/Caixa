// The page in a browser, opened from the folder with nothing running.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { shows, vault } from "./open.mjs";

let [music, home] = [];
before(async () => ([music, home] = await Promise.all([vault(), vault({ purpose: "home" })])));
afterEach(() => Promise.all([music.tidy(), home.tidy()]));
after(() => Promise.all([music.close(), home.close()]));

const playing = (page) => page.waitForFunction(() => qvideo.page.player.film.currentTime > 0.05 && qvideo.page.player.playing);
const screen = (page) => page.evaluate(() => document.querySelector(".screen").className);

test("artists, one of them, a video, and back, in one page", async () => {
  const page = await music.open();
  assert.equal(await page.title(), "Music Videos");
  await page.evaluate(() => (window.same = true));
  await page.locator(".side").getByRole("link", { name: "Artists" }).click();
  await shows(page, "Artists");
  const [first] = await page.locator(".tile .name").allTextContents();
  await page.getByRole("link", { name: first }).first().click();
  await shows(page, first);
  assert.equal(new URL(page.url()).hash, `#artist=${first.replaceAll(" ", "+")}`);
  const clip = page.locator(".clip").first();
  const name = await clip.locator(".name").textContent();
  await clip.click();
  await playing(page);
  await shows(page, name);
  assert.match(await screen(page), /large/);
  assert.match(new URL(page.url()).hash, /^#video=[0-9a-f]{16}$/);
  await page.goBack();
  await shows(page, first);
  assert.match(await screen(page), /small/);
  await playing(page); // (it went on)
  assert.equal(await page.locator(".clip.playing .name").textContent(), name);
  await page.locator(".screen video").click();
  await shows(page, name);
  assert.match(await screen(page), /large/);
  assert.equal(await page.evaluate(() => window.same), true);
  assert.deepEqual(page.complaints, []);
});

test("the next one follows, and what is looked at with it", async () => {
  const page = await music.open("#view=videos");
  const names = await page.locator(".clip .name").evaluateAll((all) => all.slice(0, 2).map((one) => one.textContent));
  await page.locator(".clip").first().click();
  await playing(page);
  const at = page.url();
  await page.evaluate(() => qvideo.page.player.seek(3.8));
  await page.waitForFunction((name) => document.querySelector("h1").textContent === name, names[1]);
  await playing(page);
  assert.notEqual(page.url(), at);
  await page.goBack(); // (not to the first video: that one is over)
  await shows(page, "Videos");
  assert.equal(new URL(page.url()).hash, "#view=videos");
  await page.getByRole("button", { name: "Stop" }).click();
  assert.equal(await page.locator(".screen").isVisible(), false);
  assert.deepEqual(page.complaints, []);
});

test("years, a year's days, a day, and what goes with a video", async () => {
  const page = await home.open();
  const years = page.getByRole("list", { name: "Years", exact: true }).locator(".tile"); // (there may be this day in other years as well)
  const year = await years.first().locator(".name").textContent();
  await years.first().click();
  await shows(page, year);
  const heads = page.locator(".grid h2 a");
  assert.match(await heads.first().textContent(), new RegExp(`^\\d+ \\w+ ${year}$`));
  const day = await heads.first().textContent();
  await heads.first().click();
  await shows(page, day);
  assert.match(new URL(page.url()).hash, new RegExp(`^#day=${year}-\\d\\d-\\d\\d$`));
  const many = await page.locator(".clip").count();
  await page.locator(".clip").last().click();
  await playing(page);
  assert.equal(await page.locator(".clip").count(), many);
  assert.deepEqual(page.complaints, []);
});

test("a link shows a video, and plays it when it is asked to", async () => {
  const mark = await (await home.open()).evaluate(() => qvideo.page.store.mark(qvideo.page.store.order[7]));
  const page = await home.open(`#video=${mark}`);
  assert.match(await screen(page), /large/);
  assert.equal(await page.evaluate(() => qvideo.page.player.playing), false);
  await page.getByRole("button", { name: "Play" }).click();
  await playing(page);
  const none = await home.open("#video=ffffffffffffffff");
  assert.match(await none.locator(".nothing").textContent(), /not here/);
  assert.deepEqual([...page.complaints, ...none.complaints], []);
});

test("only what is near the screen is in the page, wherever one is", async () => {
  const page = await music.open("#view=videos");
  assert.ok((await page.locator(".clip").count()) < 60);
  await page.evaluate(() => (document.querySelector(".middle").scrollTop = 1e7));
  const last = await page.evaluate(() => qvideo.page.store.title(qvideo.page.store.order.at(-1)));
  await page.locator(".clip", { hasText: last }).last().waitFor();
  assert.ok((await page.locator(".clip").count()) < 60);
  const [bottom, end] = await page.evaluate(() => [[...document.querySelectorAll(".clip")].at(-1).getBoundingClientRect().bottom, innerHeight]);
  assert.ok(bottom <= end);
});
