// The sound: one song after another without a silence, and what one does with it.
import assert from "node:assert/strict";
import { rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault({ recordings: 400, artists: 20 })));
after(() => made?.close());
afterEach(() => made?.tidy());

/** Notes what the two players do, with the time, from the start of the page. */
const WATCHED = () => {
  window.heard = [];
  const made = window.Audio;
  window.Audio = function () {
    const audio = new made();
    for (const name of ["playing", "ended", "pause"]) audio.addEventListener(name, () => window.heard.push({ name, src: audio.currentSrc, at: performance.now(), time: audio.currentTime }));
    return audio;
  };
};
const visit = () => made.open("#view=songs");
const now = (page) => page.evaluate(() => ({ time: qaudio.page.player.time, playing: qaudio.page.player.playing, title: document.querySelector(".player .name").textContent }));
/** Put these short songs into the queue, by their places in the order of all that are four seconds long. */
const play = (page, many = 3) =>
  page.evaluate((many) => {
    const { store } = qaudio.page;
    const rows = store.order.filter((row) => store.length[row] < 5).slice(0, many);
    qaudio.page.play(store, rows);
    return [...rows].map((row) => store.title(row));
  }, many);

test("the next song begins before the first has ended, and once only", async () => {
  const context = await made.browser.newContext();
  const page = await context.newPage();
  await page.addInitScript(WATCHED);
  await page.goto(`${made.address}#view=songs`);
  await page.waitForFunction(() => window.qaudio?.page?.store.whole);
  await page.getByRole("button", { name: "Shuffle", exact: true }).last().click(); // (a click, as browsers want one)
  await page.getByRole("button", { name: "Shuffle is on", exact: true }).click();
  const titles = await play(page, 3);
  await page.waitForFunction(() => window.heard.filter(({ name }) => name === "ended").length === 3, undefined, { timeout: 20000 });
  const heard = await page.evaluate(() => window.heard);
  const ended = heard.filter(({ name }) => name === "ended");
  const began = heard.filter(({ name }) => name === "playing").slice(-3);
  assert.equal(new Set(began.map(({ src }) => src)).size, titles.length);
  for (const k of [0, 1]) assert.ok(began[k + 1].at - ended[k].at < 5, `a silence of ${began[k + 1].at - ended[k].at} ms`);
  assert.equal((await now(page)).title, titles[2]);
  assert.equal((await now(page)).playing, false); // the last one was the last
});

test("browsing does not stop the sound", async () => {
  const page = await visit();
  await page.locator(".rows .song .name").nth(1).dblclick();
  await page.waitForFunction(() => qaudio.page.player.time > 0.3);
  const before = await now(page);
  await page.getByRole("link", { name: "Albums" }).click();
  await page.locator(".tile").nth(3).click();
  await page.locator(".about h1").waitFor();
  await page.goBack();
  const later = await now(page);
  assert.ok(later.playing && later.time > before.time);
  assert.equal(later.title, before.title);
  assert.deepEqual(page.complaints, []);
});

test("play, pause, next, previous, and another place in the song", async () => {
  const page = await visit();
  const press = (name) => page.locator(".player").getByRole("button", { name, exact: true }).click();
  await page.locator(".actions .play").click();
  const [first, second] = await page.evaluate(() => [0, 1].map((k) => qaudio.page.store.title(qaudio.page.store.order[k])));
  assert.equal((await now(page)).title, first);
  await press("Pause");
  const at = await now(page);
  assert.equal(at.playing, false);
  await press("Next");
  assert.deepEqual([(await now(page)).title, (await now(page)).playing], [second, true]);
  await press("Previous");
  assert.equal((await now(page)).title, first);
  const slider = page.getByRole("slider", { name: "Place in the song" });
  await page.waitForFunction(() => qaudio.page.player.audio.readyState > 2);
  const box = await slider.boundingBox();
  await press("Pause");
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  const { time, length } = await page.evaluate(() => ({ time: qaudio.page.player.time, length: qaudio.page.player.length }));
  assert.ok(Math.abs(time - length / 2) < length / 50, `${time} of ${length}`);
});

test("shuffle, repeat and silence say what they are", async () => {
  const page = await visit();
  const bar = page.locator(".player");
  await bar.getByRole("button", { name: "Shuffle" }).click();
  await bar.getByRole("button", { name: "Shuffle is on", pressed: true }).waitFor();
  for (const name of ["Repeat", "Repeat all is on", "Repeat one is on"]) await bar.getByRole("button", { name, exact: true }).click();
  await bar.getByRole("button", { name: "Repeat", exact: true, pressed: false }).waitFor();
  await bar.getByRole("button", { name: "Mute" }).click();
  assert.equal(await page.evaluate(() => qaudio.page.player.audio.volume), 0);
  await bar.getByRole("button", { name: "Sound on" }).click();
  assert.equal(await page.evaluate(() => qaudio.page.player.audio.volume), 1);
});

test("a file that cannot be played says so, and the next one plays", async () => {
  const page = await visit();
  const paths = await page.evaluate(() => [...qaudio.page.store.order.slice(5, 8)].map((row) => qaudio.page.store.path(row)));
  rmSync(join(made.root, paths[1]));
  writeFileSync(join(made.root, paths[1]), "no sound");
  rmSync(join(made.root, paths[0]));
  await page.evaluate(() => qaudio.page.play(qaudio.page.store, qaudio.page.store.order, 5));
  await page.getByText("could not be played").first().waitFor();
  await page.waitForFunction(() => qaudio.page.player.playing && qaudio.page.queue.at === 7 && qaudio.page.player.time > 0);
  assert.equal(await page.locator(".notes p").count(), 2);
});
