// An artist's page: who they are, their videos by year, those they are a guest on, and all of it played in that order.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { shows, vault } from "./open.mjs";

let [music, home] = [];
before(async () => ([music, home] = await Promise.all([vault(), vault({ purpose: "home", videos: 300 })])));
after(() => Promise.all([music?.close(), home?.close()]));
afterEach(() => Promise.all([music?.tidy(), home?.tidy()]));

test("their videos by year, then those as a guest, played in that order", async () => {
  const page = await music.open();
  const name = await page.evaluate(() => {
    const { store } = qvideo.page;
    const both = [...store.names.name.keys()].filter((name) => qvideo.worksOf(store, name).every((rows) => rows.length));
    return store.names.name[both.sort((a, b) => store.names.videos[b] - store.names.videos[a])[0]];
  });
  await page.goto(`${music.address}#artist=${encodeURIComponent(name)}`);
  await shows(page, name);
  const known = await page.evaluate((name) => {
    const { store } = qvideo.page;
    const who = store.named(name);
    const rows = [...store.order].filter((row) => store.who(row, "artist").includes(who) || store.who(row, "guest").includes(who));
    const own = rows.filter((row) => store.who(row, "artist").includes(who));
    return { rows: rows.length, own: own.length, years: own.map((row) => Math.floor(store.date[row] / 10000) || 9999).sort((a, b) => a - b) };
  }, name);
  assert.ok((await page.locator(".about p.quiet").nth(1).textContent()).startsWith(`${known.rows} videos · `));
  assert.ok(await page.getByRole("heading", { name: "As a guest" }).count());
  await page.locator(".actions").getByRole("button", { name: "Play" }).click();
  await page.waitForFunction(() => qvideo.page.player.playing);
  const queue = await page.evaluate((name) => {
    const { store, queue } = qvideo.page;
    const who = store.named(name);
    return queue.entries.map(({ item }) => [store.who(item, "artist").includes(who), Math.floor(store.date[item] / 10000) || 9999]);
  }, name);
  assert.equal(queue.length, known.rows);
  assert.deepEqual(queue.slice(0, known.own), known.years.map((year) => [true, year]));
  assert.ok(queue.slice(known.own).every(([own]) => !own));
  // from one of the guest's videos the rest follows
  await page.keyboard.press("Escape");
  await shows(page, name);
  await page.getByRole("group", { name: "As a guest" }).locator(".clip > a").first().click();
  assert.equal(await page.evaluate(() => qvideo.page.queue.at), known.own);
  await page.keyboard.press("Escape");
  await shows(page, name);
  await page.locator(".actions").getByRole("button", { name: "Shuffle" }).click();
  assert.equal(await page.evaluate(() => qvideo.page.queue.shuffled), true);
  assert.deepEqual(page.complaints, []);
});

test("a video says what is known of it, and leads there", async () => {
  const page = await music.open();
  const [mark, artist, year] = await page.evaluate(() => {
    const { store } = qvideo.page;
    const row = store.order.find((row) => store.date[row] && store.genres.list[store.genre[row]].length);
    return [store.mark(row), store.names.name[store.who(row, "artist")[0]], String(Math.floor(store.date[row] / 10000))];
  });
  for (const one of [artist, year]) {
    await page.goto(`${music.address}#video=${mark}`);
    await page.locator(".watched").getByRole("link", { name: one, exact: true }).click();
    await shows(page, one);
  }
  const other = await home.open();
  const [film, who, day] = await other.evaluate(() => {
    const { store } = qvideo.page;
    const row = store.order.find((row) => store.date[row] % 100 && store.tagsOf(row).length);
    return [store.mark(row), store.tags.name[store.tagsOf(row)[0]], qvideo.day(store.date[row])];
  });
  for (const one of [who, day]) {
    await other.goto(`${home.address}#video=${film}`);
    await other.locator(".watched").getByRole("link", { name: one, exact: true }).click();
    await shows(other, one);
  }
  assert.deepEqual([...page.complaints, ...other.complaints], []);
});
