// A vault of shows: the first page, a show, its years, the years of all, the stations.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault({ recordings: 480, shows: 4, long: 100 })));
after(() => made?.close());
afterEach(() => made?.tidy());

const texts = (page, what) => page.locator(what).allTextContents();
const store = (page, of) => page.evaluate(of);
const current = (page) => store(page, () => qaudio.page.queue.current);
/** The first show: it has a picture, two episodes that were heard, and a third that was begun. */
const SHOW = () => qaudio.page.store.names.name[qaudio.page.store.centre[0]];
const visitShow = async () => {
  const page = await made.open();
  const name = await store(page, SHOW);
  await page.goto(`${made.address}#show=${encodeURIComponent(name)}`);
  await page.getByRole("heading", { level: 1, name }).waitFor();
  return page;
};

test("the left side, and the first page with what was begun", async () => {
  const page = await made.open();
  assert.deepEqual(await texts(page, ".side .entry .text"), ["Home", "Shows", "Years", "Episodes", "Stations", "Playlists"]);
  assert.deepEqual(await page.locator(".middle h2").evaluateAll((all) => all.map((one) => one.firstChild.textContent)).then((all) => [all[0], all.at(-1)]), ["Go on", "Shows"]);
  const on = page.getByRole("button", { name: /^Go on with .*, 1 min left$/ });
  await on.click();
  await page.waitForFunction(() => qaudio.page.player.ready);
  assert.deepEqual([await current(page), await store(page, () => qaudio.page.player.time >= 50)], [2, true]);
  assert.equal(await page.getByLabel("Go on", { exact: true }).locator("img.picture").count(), 1); // the show with a picture gives it to its episodes
  await page.getByLabel("Shows", { exact: true }).evaluate((one) => one.scrollIntoView());
  await page.waitForFunction(() => document.querySelectorAll('[aria-label="Shows"] img.picture').length === 2);
  assert.deepEqual(page.complaints, []);
});

test("a show: who was on it, its years, and its episodes by date", async () => {
  const page = await visitShow();
  assert.deepEqual(await texts(page, ".middle h2"), ["Who was on it", "Episodes"]);
  assert.deepEqual(await texts(page, ".credits dt"), ["Host", "Cast", "Station"]);
  assert.match((await texts(page, ".credits dd"))[0], / 120$/);
  assert.equal((await texts(page, ".jumps button")).at(-1), "…");
  const dates = await store(page, () => Array.from(qaudio.page.store.episodes(qaudio.page.store.centre[0]), (row) => qaudio.page.store.date[row]));
  assert.deepEqual(dates, [...dates].sort((a, b) => (a || Infinity) - (b || Infinity))); // without a date last
  assert.equal(await page.locator(".heading").first().textContent(), String(Math.floor(dates[0] / 10000)));
  assert.match((await texts(page, ".list .song[id] .first .said"))[0], /^\d+ \w+ 19\d\d/);
  const [, second] = await texts(page, ".jumps button");
  await page.getByRole("button", { name: second, exact: true }).click();
  await page.waitForFunction((year) => [...document.querySelectorAll(".heading")].some((one) => one.textContent === year), second);
  assert.deepEqual(page.complaints, []);
});

test("one goes on, or begins with the first", async () => {
  const page = await visitShow();
  assert.match(await page.locator(".where").textContent(), /^Go on with .+ · 1 min left$/);
  await page.getByRole("button", { name: "Go on" }).click();
  await page.waitForFunction(() => qaudio.page.player.ready);
  assert.deepEqual([await current(page), await store(page, () => qaudio.page.queue.size)], [2, 120]);
  await page.evaluate(() => qaudio.page.player.seek(99));
  await page.waitForFunction(() => qaudio.page.queue.current === 3);
  assert.equal(await page.locator(".song[id] .heard [role=img]").count(), 3);
  assert.match(await page.locator(".where").textContent(), new RegExp(`^Go on with ${await store(page, () => qaudio.page.store.title(3))} · `));
  await page.getByRole("button", { name: "From the first" }).click();
  assert.equal(await current(page), 0);
});

test("a link to an episode opens its show there", async () => {
  const page = await made.open();
  const [mark, title, show] = await store(page, () => [qaudio.page.store.mark(200), qaudio.page.store.title(200), qaudio.page.store.names.name[qaudio.page.store.centre[200]]]);
  await page.goto(`${made.address}#recording=${mark}`);
  await page.getByRole("heading", { level: 1, name: show }).waitFor();
  assert.equal(await page.locator(".song.chosen .title .name").textContent(), title);
});

test("the years on the air, and the stations", async () => {
  const page = await made.open("#view=years");
  const years = await page.locator(".middle h2").evaluateAll((all) => all.map((one) => one.firstChild.textContent));
  assert.equal(years.at(-1), "Without a date");
  assert.deepEqual(years.slice(0, -1), [...years.slice(0, -1)].sort());
  await page.locator(".tile").first().click();
  await page.getByRole("heading", { level: 1, name: `${await store(page, SHOW)}, ${years[0]}` }).waitFor();
  const dates = await texts(page, ".list .song[id] .first .said");
  assert.ok(dates.length > 5 && dates.every((one) => one.endsWith(years[0])));
  await page.getByRole("link", { name: "Stations" }).click();
  await page.getByRole("heading", { level: 1, name: "Stations" }).waitFor();
  assert.deepEqual(await texts(page, ".tile .name"), ["KQZV", "WVVU", "WXYQ"]);
  await page.locator(".tile").first().click();
  await page.getByRole("heading", { level: 1, name: "KQZV" }).waitFor();
  await page.locator(".list .song[id]").nth(2).waitFor();
  assert.deepEqual(new Set(await texts(page, ".list .song[id] .station")), new Set(["KQZV"]));
  assert.deepEqual(page.complaints, []);
});

test("who was on a show leads to all they were on", async () => {
  const page = await visitShow();
  const who = page.locator(".credits dd").nth(1).locator("a").first();
  const name = await who.textContent();
  await who.click();
  await page.getByRole("heading", { level: 1, name }).waitFor();
  assert.match(await page.locator(".top .quiet").last().textContent(), /episodes/);
});
