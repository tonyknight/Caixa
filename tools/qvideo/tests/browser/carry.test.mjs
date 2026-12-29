// Videos dragged onto a playlist on the left.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { put, shows, vault } from "./open.mjs";

let made;
before(async () => {
  made = await vault({ videos: 300, long: 20 });
  put(made.root, "Boat.json", { title: "Boat", track: [] });
  put(made.root, "Ferry.json", { title: "Ferry", track: [] });
  put(made.root, "Seventies.json", { title: "Seventies", query: "year:1970..1979" });
});
after(() => made?.close());
afterEach(() => made?.tidy());

const clip = (page, k) => page.locator(".clip").nth(k);
const line = (page, k) => page.locator(".lines .entry-line").nth(k);
const title = (page, k) => page.evaluate((k) => qvideo.page.store.title(qvideo.page.store.order[k]), k);
const entry = (page, name) => page.locator(`.side [data-list="${name}"]`);
const middle = async (one) => {
  const { x, y, width, height } = await one.boundingBox();
  return [x + width / 2, y + height / 2];
};
const on = (page, name) => page.evaluate((name) => [...qvideo.page.store.lists.rows(qvideo.page.store.lists.named(name))].map((row) => qvideo.page.store.title(row)), name);
/** Hold something, and bring it above something else, without letting go. */
async function bring(page, from, to) {
  await page.mouse.move(...(await middle(from)));
  await page.mouse.down();
  await page.mouse.move(...(await middle(to)), { steps: 8 });
}
const told = (page, text) => page.locator(".notes").getByText(text).waitFor();

test("a still onto a playlist: held by its picture or its name, and nothing is opened or played", async () => {
  const page = await made.open("#view=videos");
  const [a, b] = [await title(page, 0), await title(page, 1)];
  await bring(page, clip(page, 0).locator(".picture"), entry(page, "Boat"));
  assert.equal(await page.locator(".carried").textContent(), a);
  assert.deepEqual(await page.locator(".side .over").evaluateAll((all) => all.map((one) => one.title)), ["Boat"]);
  await page.mouse.up();
  await told(page, `“${a}” added to “Boat”.`);
  assert.equal(await entry(page, "Boat").locator(".many").textContent(), "1");
  assert.equal(await page.locator(".carried, .fresh, .taking, .carrying, .strip").count(), 0);
  await bring(page, clip(page, 1).locator(".name"), entry(page, "Boat"));
  await page.mouse.up();
  await bring(page, clip(page, 0).locator(".picture"), entry(page, "Boat"));
  await page.mouse.up();
  await told(page, `“${a}” is on “Boat” already.`);
  assert.deepEqual(await on(page, "Boat"), [a, b]);
  await page.waitForTimeout(100);
  assert.deepEqual(await page.evaluate(() => [qvideo.page.state.view, qvideo.page.queue.size, String(getSelection())]), ["videos", 0, ""]);
  await clip(page, 1).locator(".picture").click(); // a click is one, still
  await page.waitForFunction(() => qvideo.page.state.video);
  assert.deepEqual(page.complaints, []);
});

test("a playlist that keeps itself up to date takes none; Escape, or anywhere else, and nothing happens", async () => {
  const page = await made.open("#view=videos");
  const all = () => page.evaluate(() => JSON.stringify(qvideo.page.store.lists.all.map(({ title, items }) => [title, items])));
  const before = await all();
  await bring(page, clip(page, 0).locator(".picture"), entry(page, "Seventies"));
  assert.equal(await page.locator(".side .over, .carried.fits").count(), 0);
  assert.ok(Number(await entry(page, "Seventies").evaluate((one) => getComputedStyle(one).opacity)) < 0.6);
  await page.mouse.up();
  await bring(page, clip(page, 0).locator(".picture"), page.locator(".side .entry", { hasText: "Artists" }));
  await page.mouse.up();
  await bring(page, clip(page, 0).locator(".picture"), entry(page, "Boat"));
  await page.keyboard.press("Escape");
  assert.equal(await page.locator(".carried, .fresh").count(), 0);
  await page.mouse.up();
  assert.equal(await all(), before);
  assert.equal(await page.evaluate(() => qvideo.page.state.view), "videos");
  assert.equal(await page.locator(".notes p").count(), 0);
});

test("a new playlist: only its name is asked for", async () => {
  const page = await made.open("#view=videos");
  const a = await title(page, 1);
  await page.mouse.move(...(await middle(clip(page, 1).locator(".picture"))));
  await page.mouse.down();
  await page.mouse.move(400, 300, { steps: 4 });
  await page.mouse.move(...(await middle(page.locator(".fresh .entry"))), { steps: 4 });
  await page.mouse.up();
  await page.getByRole("dialog").getByLabel("Name").fill("For the train");
  await page.getByRole("dialog").getByRole("button", { name: "Save" }).click();
  await told(page, "“For the train” is a playlist now.");
  assert.deepEqual(await on(page, "For the train"), [a]);
  assert.deepEqual(page.complaints, []);
});

test("from the page of a playlist its videos go onto another one, and in it they are put in order", async () => {
  const page = await made.open();
  await page.evaluate(() => {
    const { store } = qvideo.page;
    store.lists.make("Walk", { rows: store.order.slice(20, 25) });
    qvideo.page.go(store, { playlist: "Walk" });
  });
  await shows(page, "Walk");
  const [a, b, c, d, e] = await on(page, "Walk");
  await bring(page, line(page, 0).locator(".words"), line(page, 2).locator(".words"));
  await page.mouse.move(...(await middle(line(page, 2).locator(".words"))).map((at, k) => at + 25 * k));
  assert.equal(await page.locator(".carried:visible").count(), 0);
  await page.locator(".drop").waitFor();
  await page.mouse.up();
  assert.deepEqual(await on(page, "Walk"), [b, c, a, d, e]);
  await bring(page, line(page, 0).locator(".words"), entry(page, "Ferry"));
  assert.equal(await page.locator(".drop").count(), 0);
  await page.mouse.up();
  assert.deepEqual(await on(page, "Ferry"), [b]);
  await bring(page, line(page, 3).locator(".words"), entry(page, "Walk")); // (it is there)
  await page.mouse.up();
  assert.deepEqual(await on(page, "Walk"), [b, c, a, d, e]);
  assert.deepEqual(page.complaints, []);
});

test("many playlists: at the end of the left side it goes on, and a new one is always at hand", async () => {
  const page = await made.open("#view=videos");
  await page.evaluate(() => {
    for (let k = 10; k < 60; k++) qvideo.page.store.lists.make(`Tape ${k}`, { rows: [] });
  });
  const side = await page.locator(".side").boundingBox();
  await page.mouse.move(...(await middle(clip(page, 0).locator(".picture"))));
  await page.mouse.down();
  await page.mouse.move(100, side.y + side.height - 60, { steps: 4 });
  const fresh = await page.locator(".fresh").boundingBox();
  assert.ok(fresh.y + fresh.height <= side.y + side.height + 1, JSON.stringify(fresh));
  await page.mouse.move(100, side.y + side.height - 8);
  await page.waitForFunction(() => {
    const side = document.querySelector(".side");
    return side.scrollTop > 0 && side.scrollTop + side.clientHeight >= side.scrollHeight - 1;
  });
  await page.mouse.move(...(await middle(entry(page, "Tape 58"))));
  await page.mouse.up();
  assert.equal(await entry(page, "Tape 58").locator(".many").textContent(), "1");
});
