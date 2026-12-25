// The years, what was played most, and what was played lately.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault({ recordings: 600, artists: 30 })));
after(() => made?.close());
afterEach(async () => made?.tidy());
const tiles = (page, name) => page.getByLabel(name, { exact: true }).locator(".tile .name").allTextContents();

test("year by year, what was added, the most played first", async () => {
  const page = await made.open();
  await page.locator(".side").getByText("Years").click();
  await page.locator("h1").getByText("Years").waitFor();
  const years = await page.locator("[id^=added-]").evaluateAll((all) => all.map((one) => Number(one.firstChild.textContent)));
  assert.ok(years.length > 10);
  assert.deepEqual(years, [...years].sort((a, b) => b - a));
  const [year] = years;
  const expected = await page.evaluate((year) => {
    const { store } = qaudio.page;
    const plays = new Map();
    for (let row = 0; row < store.count; row++) if (Math.floor(store.added[row] / 10000) === year) plays.set(store.album[row], (plays.get(store.album[row]) ?? 0) + store.plays[row]);
    const [most] = [...plays].sort((a, b) => b[1] - a[1]);
    return [store.albums.title[most[0]], most[1]];
  }, year);
  const first = page.getByLabel(String(year), { exact: true }).locator(".tile").first();
  assert.equal(await first.locator(".name").textContent(), expected[0]);
  assert.equal(await first.locator(".more").textContent(), `played ${expected[1]} times`);

  // to one far down, by the numbers at the edge
  const last = years.at(-1);
  await page.locator(".jumps").getByRole("button", { name: String(last) }).click();
  await page.waitForFunction((id) => document.getElementById(id).getBoundingClientRect().top < innerHeight, `added-${last}`);

  // and to its songs, those that were played most first
  await page.locator(`#added-${last} + p a`).click();
  await page.locator(".list").waitFor();
  assert.match(decodeURIComponent(await page.evaluate(() => location.hash)), new RegExp(`q=added:${last}&sort=-plays`));
  const plays = (await page.locator(".cell.plays").allTextContents()).map((one) => Number(one || 0));
  assert.deepEqual(plays, [...plays].sort((a, b) => b - a));
  assert.ok(plays[0] > 0);
  assert.deepEqual(page.complaints, []);
});

test("plays and stars are columns; a click sorts by them, the most first", async () => {
  const page = await made.open("#view=songs");
  await page.getByRole("columnheader", { name: "Plays" }).getByRole("button").click();
  await page.waitForFunction(() => location.hash.includes("sort=-plays"));
  await page.locator(".rows .given").first().waitFor();
  await page.getByRole("columnheader", { name: "Plays" }).getByRole("button").click();
  await page.waitForFunction(() => location.hash.includes("sort=plays"));
  await page.getByRole("columnheader", { name: "Plays" }).getByRole("button").click();
  await page.waitForFunction(() => !location.hash.includes("sort"));
  await page.goto(`${made.address}#view=albums&sort=-plays`);
  assert.equal(await page.locator(".orders [aria-current]").textContent(), "Most played");
  assert.deepEqual(page.complaints, []);
});

test("on an artist's page, what was played most", async () => {
  const page = await made.open();
  const name = await page.evaluate(() => qaudio.page.store.names.name[qaudio.page.store.centred()[0]]);
  await page.goto(`${made.address}#artist=${encodeURIComponent(name)}`);
  const list = page.getByRole("grid", { name: "Played most" });
  await list.waitFor();
  assert.equal(await list.locator(".rows .song").count(), 5);
});

test("what was played here is remembered for the first page", async () => {
  const page = await made.open("#view=songs");
  const [title, album] = await page.evaluate(() => {
    const { store } = qaudio.page;
    const row = store.order.find((row) => !store.plays[row]);
    qaudio.page.play(store, Uint32Array.of(row));
    qaudio.page.player.setSpeed(4);
    return [store.title(row), store.albums.title[store.album[row]]];
  });
  await page.waitForFunction(() => qaudio.remember(`played ${qaudio.page.store.said.vault}`)?.length === 1);
  await page.goto(`${made.address}`);
  await page.reload();
  await page.waitForFunction(() => qaudio.page.store.whole);
  assert.equal((await tiles(page, "Played lately"))[0], album, title);
  assert.deepEqual(page.complaints, []);
});
