// Songs dragged from a list onto a playlist on the left.
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { library, serve } from "./open.mjs";

const KEEP = `
import sys
from pathlib import Path
from qaudio import index, playlists
from qaudio.vault import Vault
with Vault.open(Path(sys.argv[1])) as vault:
    assert not playlists.keep(vault).failed
    index.write(vault)
`;
let made;
before(async () => {
  made = await library({ recordings: 500, artists: 20, episodes: 40, shows: 3, long: 4 });
  const folder = join(made.root, "Music", "Playlists");
  mkdirSync(folder, { recursive: true });
  for (const [title, more] of [["Boat", { track: [] }], ["Ferry", { track: [] }], ["Seventies", { query: "year:1970..1979" }]]) writeFileSync(join(folder, `${title}.json`), JSON.stringify({ playlist: { title, ...more } }));
  python("-c", KEEP, join(made.root, "Music"));
});
after(() => made?.close());
afterEach(() => made?.tidy());

const song = (page, k) => page.locator(".list .song[id]").nth(k);
const names = (page, ...some) => page.locator(".list .song[id] .name").evaluateAll((all, some) => some.map((k) => all[k].textContent), some);
const entry = (page, title) => page.locator(`.side [data-list="${title}"]`);
const middle = async (one) => {
  const { x, y, width, height } = await one.boundingBox();
  return [x + width / 2, y + height / 2];
};
/** What is on a playlist, by its titles. */
const on = (page, title) => page.evaluate((title) => {
  const { store } = qaudio.page.stores.length > 1 ? { store: qaudio.page.stores.find((store) => store.lists?.named(title)) } : qaudio.page;
  return [...store.lists.rows(store.lists.named(title))].map((row) => store.title(row));
}, title);
/** Hold something, and bring it above something else, without letting go. */
async function bring(page, from, to) {
  await page.mouse.move(...(await middle(from)));
  await page.mouse.down();
  await page.mouse.move(...(await middle(to)), { steps: 8 });
}
const carried = (page) => page.locator(".carried");
const told = (page, text) => page.locator(".notes").getByText(text).waitFor();

test("one song, and several that are chosen, onto a playlist on the left", async () => {
  const page = await made.open("#vault=Music&view=songs");
  const [a, b, c, d] = await names(page, 0, 2, 3, 4);
  await bring(page, song(page, 0).locator(".length"), entry(page, "Boat"));
  assert.equal(await carried(page).textContent(), a);
  assert.deepEqual(await page.locator(".side .over").evaluateAll((all) => all.map((one) => one.title)), ["Boat"]);
  await page.mouse.up();
  await told(page, `“${a}” added to “Boat”.`);
  assert.deepEqual(await on(page, "Boat"), [a]);
  assert.equal(await entry(page, "Boat").locator(".many").textContent(), "1");
  assert.equal(await carried(page).count() + await page.locator(".fresh, .taking, .carrying").count(), 0);

  await song(page, 2).locator(".length").click();
  await song(page, 4).locator(".length").click({ modifiers: ["Shift"] });
  await bring(page, song(page, 3).locator(".length"), entry(page, "Boat"));
  assert.equal(await carried(page).textContent(), "3 songs");
  await page.mouse.up();
  assert.deepEqual(await on(page, "Boat"), [a, b, c, d]);

  // One that is not among the chosen ones goes alone; what is there already is not put there twice.
  await bring(page, song(page, 0).locator(".length"), entry(page, "Boat"));
  await page.mouse.up();
  await told(page, `“${a}” is on “Boat” already.`);
  await song(page, 5).locator(".length").click({ modifiers: ["Shift"] });
  await bring(page, song(page, 1).locator(".length"), entry(page, "Boat"));
  await page.mouse.up();
  await told(page, "2 songs added to “Boat”. 4 were on it already.");
  assert.equal(await entry(page, "Boat").locator(".many").textContent(), "6");
  assert.equal(await page.evaluate(() => qaudio.page.state.view), "songs");
  assert.equal(await page.evaluate(() => qaudio.page.queue.size), 0);
  assert.deepEqual(page.complaints, []);
});

test("held by a link, or by the number, it is carried too, and nothing is opened, played or marked", async () => {
  const page = await made.open("#vault=Music&view=songs");
  const address = page.url();
  const all = [];
  for (const [k, what] of [".artist a", ".first", ".more button"].entries()) {
    all.push(...(await names(page, k)));
    await song(page, k).hover();
    await bring(page, song(page, k).locator(what).first(), entry(page, "Ferry"));
    await page.mouse.up();
  }
  assert.deepEqual(await on(page, "Ferry"), all);
  // Let go where it was taken: neither.
  const [x, y] = await middle(song(page, 6).locator(".artist a"));
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 30, y + 90, { steps: 4 });
  await page.mouse.move(x, y, { steps: 4 });
  await page.mouse.up();
  await page.waitForTimeout(100);
  assert.equal(page.url(), address);
  assert.equal(await page.evaluate(() => String(getSelection()) + qaudio.page.queue.size), "0");
  await song(page, 6).locator(".artist a").click(); // a click is one, still
  await page.waitForFunction(() => qaudio.page.state.artist);
  assert.deepEqual(page.complaints, []);
});

test("a playlist that keeps itself up to date takes none; Escape, or anywhere else, and nothing happens", async () => {
  const page = await made.open("#vault=Music&view=songs");
  const before = await page.evaluate(() => JSON.stringify(qaudio.page.store.lists.all.map(({ title, items }) => [title, items])));
  await bring(page, song(page, 0).locator(".length"), entry(page, "Seventies"));
  assert.equal(await page.locator(".side .over, .carried.fits").count(), 0);
  assert.ok(Number(await entry(page, "Seventies").evaluate((one) => getComputedStyle(one).opacity)) < 0.6);
  await page.mouse.up();
  await bring(page, song(page, 0).locator(".length"), page.locator(".side .entry:visible", { hasText: "Albums" }));
  await page.mouse.up();
  await bring(page, song(page, 0).locator(".length"), page.locator(".player"));
  await page.mouse.up();
  await bring(page, song(page, 0).locator(".length"), entry(page, "Boat"));
  await page.keyboard.press("Escape");
  assert.equal(await page.locator(".carried, .fresh").count(), 0);
  await page.mouse.up();
  assert.equal(await page.evaluate(() => JSON.stringify(qaudio.page.store.lists.all.map(({ title, items }) => [title, items]))), before);
  assert.equal(await page.evaluate(() => qaudio.page.state.view), "songs");
  assert.equal(await page.locator(".notes p").count(), 0);
  assert.deepEqual(page.complaints, []);
});

test("a new playlist: only its name is asked for, also when there is none yet", async () => {
  const page = await made.open("#vault=Radio&view=episodes");
  assert.equal(await page.locator(".side .lists:visible").count(), 0);
  const [a] = await names(page, 1);
  await page.mouse.move(...(await middle(song(page, 1).locator(".length"))));
  await page.mouse.down();
  await page.mouse.move(400, 300, { steps: 4 });
  await page.mouse.move(...(await middle(page.locator(".fresh .entry"))), { steps: 4 });
  await page.mouse.up();
  await page.getByRole("dialog").getByLabel("Name").fill("For the train");
  await page.getByRole("dialog").getByRole("button", { name: "Save" }).click();
  await told(page, "“For the train” is a playlist now.");
  assert.deepEqual(await on(page, "For the train"), [a]);
  assert.equal(await entry(page, "For the train").locator(".many").textContent(), "1");
  assert.deepEqual(page.complaints, []);
});

test("on its own page a playlist is put in order as before, and its songs go onto another one", async () => {
  const page = await made.open("#vault=Music");
  await page.evaluate(() => {
    const { store } = qaudio.page;
    store.lists.make("Walk", { rows: store.order.slice(20, 25) });
    qaudio.page.go(store, { playlist: "Walk" });
  });
  await page.locator("h1").getByText("Walk").waitFor();
  const [a, b, c, d, e] = await names(page, 0, 1, 2, 3, 4);
  await bring(page, song(page, 0).locator(".length"), song(page, 2).locator(".length"));
  await page.mouse.move(...(await middle(song(page, 2).locator(".length"))).map((at, k) => at + 15 * k));
  assert.equal(await page.locator(".carried:visible").count(), 0);
  await page.locator(".drop").waitFor();
  await page.mouse.up();
  assert.deepEqual(await names(page, 0, 1, 2, 3, 4), [b, c, a, d, e]);
  await bring(page, song(page, 0).locator(".length"), entry(page, "Boat"));
  assert.equal(await page.locator(".drop").count(), 0);
  await page.mouse.up();
  assert.deepEqual(await on(page, "Boat"), [b]);
  await bring(page, song(page, 3).locator(".length"), entry(page, "Walk")); // (it is there)
  await page.mouse.up();
  assert.deepEqual(await names(page, 0, 1, 2, 3, 4), [b, c, a, d, e]);
  assert.deepEqual(page.complaints, []);
});

test("from a search of all vaults: onto the playlists of its own", async () => {
  const page = await made.open("#q=year:1900..2020");
  await page.waitForFunction(() => qaudio.page.stores.every(({ whole }) => whole));
  await page.locator(".list").nth(1).waitFor();
  assert.equal(await entry(page, "Boat").isVisible(), false);
  const [a] = await names(page, 0);
  await page.mouse.move(...(await middle(song(page, 0).locator(".length"))));
  await page.mouse.down();
  await page.mouse.move(500, 400, { steps: 4 });
  await page.mouse.move(...(await middle(entry(page, "Boat"))), { steps: 4 });
  assert.equal(await page.locator(".side .taking .lists").count(), 1);
  await page.mouse.up();
  assert.deepEqual(await on(page, "Boat"), [a]);
  assert.equal(await entry(page, "Boat").isVisible(), false);
  assert.deepEqual(page.complaints, []);
});

test("many playlists: at the end of the left side it goes on, and a new one is always at hand", async () => {
  const page = await made.open("#vault=Music&view=songs");
  await page.evaluate(() => {
    const { lists } = qaudio.page.store;
    for (let k = 10; k < 60; k++) lists.make(`Tape ${k}`, { rows: [] });
  });
  const side = await page.locator(".side").boundingBox();
  await page.mouse.move(...(await middle(song(page, 0).locator(".length"))));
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
  assert.deepEqual(page.complaints, []);
});

test("with the service it is in the playlist's file", async () => {
  const service = await serve(join(made.root, "Music"));
  try {
    const page = await made.open("#view=songs", { at: service.address });
    await song(page, 1).locator(".length").click();
    await song(page, 2).locator(".length").click({ modifiers: ["Shift"] });
    const two = await names(page, 1, 2);
    await bring(page, song(page, 2).locator(".length"), entry(page, "Ferry"));
    await page.mouse.up();
    await told(page, "2 songs added to “Ferry”.");
    const file = () => JSON.parse(readFileSync(join(made.root, "Music", "Playlists", "Ferry.json"), "utf-8")).playlist.track.map(({ title }) => title);
    for (let k = 0; k < 50 && !file().length; k++) await page.waitForTimeout(100);
    assert.deepEqual(file(), two);
    assert.deepEqual(page.complaints, []);
  } finally {
    await service.stop();
  }
});
