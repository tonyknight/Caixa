// The page, opened from its folder: artists, albums and songs, and how one goes from one to another.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault()));
after(() => made?.close());
afterEach(async () => made?.tidy());

const heading = (page) => page.locator("h1").textContent();
/** A click changes the address first, and then the page. */
const headed = (page, text) => page.waitForFunction((text) => document.querySelector("h1")?.textContent === text, text);
const shown = (page) => page.locator(".rows .song").evaluateAll((all) => all.map((one) => Number(one.id.split("-")[1])));

test("from the artists to an artist, an album, and back", async () => {
  const page = await made.open("#view=artists");
  assert.equal(await heading(page), "Artists");
  assert.match(await page.locator(".top p").textContent(), /^\d+ artists$/);
  const artist = await page.locator(".tile .name").nth(4).textContent();
  await page.locator(".tile").nth(4).click();
  await headed(page, artist);
  const album = await page.locator(".tile .name").first().textContent();
  await page.locator(".tile").first().click();
  await headed(page, album);
  const { titles, rows } = await page.evaluate((title) => {
    const { store } = qaudio.page;
    return { rows: store.inAlbum.of(store.titled(title)).length, titles: [...store.inAlbum.of(store.titled(title))].map((row) => store.title(row)) };
  }, album);
  assert.equal(await page.locator(".list").getAttribute("aria-rowcount"), String(rows));
  assert.deepEqual(await page.locator(".song .name").allTextContents(), titles);
  await page.getByRole("link", { name: artist }).first().click();
  await headed(page, artist);
  await page.goBack();
  await headed(page, album);
  assert.deepEqual(page.complaints, []);
});

test("only what is on the screen is drawn, wherever one scrolls", async () => {
  const page = await made.open("#view=songs");
  assert.ok((await shown(page)).length < 50);
  for (const to of [40000, 80000, 500, 0]) {
    await page.locator(".middle").evaluate((middle, to) => (middle.scrollTop = to), to);
    await page.waitForTimeout(60);
    const lines = await shown(page);
    assert.ok(lines.length < 60 && lines.length > 10, `${lines.length} lines`);
    assert.deepEqual(lines, lines.map((_, k) => lines[0] + k)); // in order, and none is missing
    assert.equal(await page.locator(".rows .song .name").first().textContent(), await page.evaluate((line) => qaudio.page.store.title(qaudio.page.store.order[line]), lines[0]));
  }
  await page.goto(`${made.address}#view=albums`);
  assert.ok((await page.locator(".tile").count()) < 60);
});

test("back is where one was", async () => {
  const page = await made.open("#view=songs");
  await page.locator(".middle").evaluate((middle) => (middle.scrollTop = 30000));
  await page.waitForTimeout(100);
  await page.locator(".rows .song .album a").nth(20).click();
  await page.locator(".about").waitFor();
  assert.equal(await page.locator(".middle").evaluate((middle) => middle.scrollTop), 0);
  await page.goBack();
  assert.equal(await page.locator(".middle").evaluate((middle) => middle.scrollTop), 30000);
});

test("a list with the keys alone", async () => {
  const page = await made.open("#view=songs");
  await page.locator(".list").focus();
  for (const key of ["ArrowDown", "ArrowDown", "ArrowDown", "PageDown", "ArrowUp"]) await page.keyboard.press(key);
  const chosen = () => page.locator(".song.chosen").evaluate((one) => Number(one.id.split("-")[1]));
  const line = await chosen();
  assert.ok(line > 5);
  await page.keyboard.press("Enter");
  assert.equal(await page.evaluate(() => qaudio.page.queue.at), line);
  await page.locator(".song.playing").waitFor();
  await page.keyboard.press("End");
  assert.equal(await chosen(), 1999);
  await page.keyboard.press("Home");
  assert.equal(await chosen(), 0);
  const { top, bottom } = await page.locator(".song.chosen").evaluate((one) => one.getBoundingClientRect());
  const head = await page.locator(".heads").evaluate((one) => one.getBoundingClientRect().bottom);
  assert.ok(top >= head && bottom < 720, `${top}, beneath ${head}`);
});

test("a lasting link shows the song where it belongs", async () => {
  const page = await made.open("#view=songs");
  const { mark, title, album } = await page.evaluate(() => {
    const { store } = qaudio.page;
    const row = store.order[777];
    return { mark: store.mark(row), title: store.title(row), album: store.albums.title[store.album[row]] };
  });
  await page.goto(`${made.address}#recording=${mark}`);
  await page.locator(".song.chosen").waitFor();
  await headed(page, album);
  assert.equal(await page.locator(".song.chosen .name").textContent(), title);
  for (const wrong of ["#recording=0123456789abcdef", "#artist=Nobody At All", "#album=Nothing"]) {
    await page.goto(made.address + wrong);
    await page.getByText("not here").waitFor();
  }
  assert.deepEqual(page.complaints, []);
});

test("without scripts, the page says what the folder is", async () => {
  const page = await made.open("", { javaScriptEnabled: false });
  assert.match(await page.locator("body").innerText(), /This folder holds 2,000 songs[^]*How the folder is arranged/);
});

test("on a telephone nothing is wider than the screen", async () => {
  for (const hash of ["", "#view=songs", "#view=albums", "#view=genres", "#q=year:1970..1979"]) {
    const page = await made.open(hash, { viewport: { width: 380, height: 700 }, isMobile: true, hasTouch: true });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 380);
    assert.ok(await page.evaluate(() => ((one) => one.scrollWidth === one.clientWidth)(document.querySelector(".middle"))), hash);
  }
});
