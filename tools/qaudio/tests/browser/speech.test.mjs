// Listening to speech: going on, back and forward, slower and faster, heard, and the next episode.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault({ recordings: 80, shows: 4, long: 100 })));
after(() => made?.close());
afterEach(() => made?.tidy());

const now = (page) =>
  page.evaluate(() => {
    const { player, queue, store } = qaudio.page;
    return { row: queue.current, time: player.time, playing: player.playing, speed: player.audio.playbackRate, coming: queue.size - queue.at - 1, place: store.place[queue.current], heard: store.heard[queue.current] > 0 };
  });
const play = (page, row) => page.evaluate((row) => qaudio.page.play(qaudio.page.store, Uint32Array.of(row)), row);
const seek = (page, time) => page.evaluate((time) => qaudio.page.player.seek(time), time);
const ready = (page) => page.waitForFunction(() => qaudio.page.player.ready && !qaudio.page.player.audio.seeking);
/** The first click, which browsers want before anything may sound. */
const click = (page) => page.locator(".middle").click({ position: { x: 2, y: 2 } });

test("an episode goes on where it was left, also after the browser was closed", async () => {
  const page = await made.open("#view=episodes");
  await click(page);
  await play(page, 10);
  await ready(page);
  await seek(page, 60);
  await play(page, 11);
  assert.ok((await now(page)).time < 2);
  await play(page, 10);
  await ready(page);
  assert.ok((await now(page)).time >= 59.9, "back at the first one");
  await seek(page, 70);
  await page.waitForFunction(() => qaudio.page.player.time > 70);
  await page.reload();
  await page.waitForFunction(() => window.qaudio?.page?.player.ready);
  const { row, time, playing } = await now(page);
  assert.deepEqual([row, playing], [10, false]);
  assert.ok(time >= 69 && time < 75, `at ${time}`);
  await play(page, 12);
  await play(page, 10);
  await ready(page);
  assert.ok((await now(page)).time >= 69);
  assert.deepEqual(page.complaints, []);
});

test("15 seconds back and 30 forward, with buttons and keys, and no shuffle", async () => {
  const page = await made.open("");
  await click(page);
  await play(page, 20);
  await ready(page);
  const bar = page.locator(".player");
  await bar.getByRole("button", { name: "30 seconds forward" }).click();
  assert.equal(Math.floor((await now(page)).time / 3), 10);
  await page.keyboard.press("ArrowRight");
  assert.equal(Math.floor((await now(page)).time / 5), 12);
  await bar.getByRole("button", { name: "15 seconds back" }).click();
  await page.keyboard.press("ArrowLeft");
  assert.equal(Math.floor((await now(page)).time / 5), 6);
  assert.equal(await bar.getByRole("button", { name: /Shuffle|Repeat/ }).count(), 0);
  await page.keyboard.press("s");
  assert.equal(await page.evaluate(() => qaudio.page.queue.shuffled), false);
});

test("slower and faster, for every episode from then on", async () => {
  const page = await made.open("");
  await click(page);
  await play(page, 20);
  const speed = page.getByRole("button", { name: /^Speed/ });
  assert.equal(await speed.textContent(), "1×");
  await speed.click();
  assert.equal(await page.getByRole("menuitemradio", { name: "1×", exact: true }).getAttribute("aria-checked"), "true");
  await page.getByRole("menuitemradio", { name: "1.5×" }).click();
  assert.equal((await now(page)).speed, 1.5);
  assert.equal(await page.evaluate(() => qaudio.page.player.audio.preservesPitch), true);
  await play(page, 21);
  assert.equal((await now(page)).speed, 1.5);
  await page.keyboard.press("<");
  await page.keyboard.press("<");
  assert.equal(await speed.textContent(), "1.1×");
  await page.reload();
  await page.waitForFunction(() => window.qaudio?.page?.player.ready);
  assert.equal((await now(page)).speed, 1.1);
});

test("heard to its end it is marked, and the show's next episode follows", async () => {
  const page = await made.open("#view=episodes");
  await click(page);
  await play(page, 30);
  await ready(page);
  assert.equal((await now(page)).coming, 1);
  await seek(page, 99);
  await page.waitForFunction(() => qaudio.page.queue.current === 31, undefined, { timeout: 5000 });
  const { playing, coming } = await now(page);
  assert.deepEqual([playing, coming], [true, 1]);
  assert.deepEqual(await page.evaluate(() => [30, 31].map((row) => qaudio.page.store.heard[row] > 0)), [true, false]);
  await page.goto(`${made.address}#q=heard:yes`);
  await page.locator(".list .song[id]").nth(2).waitFor();
  assert.equal(await page.locator(".list .song[id] .heard").getByRole("img", { name: "Heard" }).count(), 3); // (two were from the start)
});

test("the last episode of a show is the last", async () => {
  const page = await made.open("");
  await click(page);
  const last = await page.evaluate(() => {
    const { store } = qaudio.page;
    const all = store.episodes(store.centre[0]);
    return all[all.length - 1];
  });
  await play(page, last);
  assert.equal((await now(page)).coming, 0);
});

test("marked by hand, for one and for several, and begun anew", async () => {
  const page = await made.open("#view=episodes");
  const lines = page.locator(".list .song[id]");
  const marks = page.locator(".list .song[id] .heard [role=img]");
  await page.waitForTimeout(100);
  const before = await marks.count();
  const choose = async (name) => page.getByRole("menuitem", { name, exact: true }).click();
  await lines.nth(5).locator(".length").click({ button: "right" });
  await choose("Mark as heard");
  assert.equal(await marks.count(), before + 1);
  await lines.nth(5).locator(".length").click();
  await lines.nth(8).locator(".length").click({ modifiers: ["Shift"] });
  await lines.nth(7).locator(".length").click({ button: "right" });
  await choose("Mark as heard");
  assert.equal(await marks.count(), before + 4);
  await lines.nth(7).locator(".length").click({ button: "right" });
  await choose("Mark as not heard");
  assert.equal(await marks.count(), before);
  await lines.nth(9).locator(".length").dblclick();
  await ready(page);
  await seek(page, 50);
  await lines.nth(10).locator(".length").dblclick();
  assert.match(await lines.nth(9).locator(".heard").textContent(), /min left/);
  await lines.nth(9).locator(".length").click({ button: "right" });
  await choose("From the beginning");
  await ready(page);
  assert.ok((await now(page)).time < 3);
  assert.deepEqual(page.complaints, []);
});
