// What stands on the left: each way in with how many there are, and each playlist with its songs.
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { library } from "./open.mjs";

const KEEP = `
import sys
from pathlib import Path
from qaudio import index, playlists
from qaudio.vault import Vault
with Vault.open(Path(sys.argv[1])) as vault:
    assert not playlists.keep(vault).failed
    index.write(vault)
`;
const LONG = "Everything that was ever played on the way to the sea and back again";
let made;
before(async () => {
  made = await library({ recordings: 1500, artists: 60, episodes: 90, shows: 4, long: 4 });
  const folder = join(made.root, "Music", "Playlists");
  mkdirSync(folder, { recursive: true });
  for (const [name, more] of [["Quiet", { query: "year:1970..1979" }], [LONG, { track: [{ title: "Not here" }] }]]) {
    writeFileSync(join(folder, `${name}.json`), JSON.stringify({ playlist: { title: name, ...more } }));
  }
  python("-c", KEEP, join(made.root, "Music"));
});
after(() => made?.close());
afterEach(() => made?.tidy());

/** What stands on the left, as `{ name: how many }`. */
const side = (page) => page.locator(".side .entry:visible").evaluateAll((all) => Object.fromEntries(all.map((one) => [one.querySelector(".text").textContent, one.querySelector(".many:not([hidden])")?.textContent])));
const headed = (page, text) => page.waitForFunction((text) => document.querySelector("h1")?.textContent === text, text);
const said = (page) => page.locator(".top p.quiet").last().textContent();

test("every way in says how many there are, as its page does", async () => {
  const page = await made.open("#vault=Music");
  const all = await side(page);
  assert.deepEqual(Object.keys(all).slice(0, 9), ["All vaults", "Music", "Artists", "Albums", "Songs", "Genres", "Decades", "Years", "Playlists"]);
  assert.deepEqual([all["All vaults"], all.Music], [undefined, undefined]);
  assert.match(all.Songs, /^1,\d{3}$/);
  for (const view of ["Artists", "Albums", "Songs", "Genres", "Decades", "Playlists"]) {
    await page.locator(".side .entry:visible", { hasText: view }).first().click();
    await headed(page, view);
    assert.equal((await said(page)).split(" ")[0], all[view], view);
  }
  await page.locator(".side .entry:visible", { hasText: "Years" }).first().click();
  await headed(page, "Years");
  assert.equal(String(await page.locator(".middle h2").count()), all.Years);
  assert.ok(await page.getByRole("link", { name: `Years ${all.Years}`, exact: true }).isVisible()); // (so a screen reader says it)
  assert.deepEqual(page.complaints, []);
});

/** How much two colours differ, as WCAG counts it: text needs 4.5. */
function contrast(...colours) {
  const [a, b] = colours.map((colour) => {
    const [r, g, b] = colour.map((c) => (c / 255 <= 0.04045 ? c / 255 / 12.92 : ((c / 255 + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  });
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

test("the numbers are orange and bold, with nothing behind them, by day and by night", async () => {
  for (const [colorScheme, orange] of [["light", [163, 76, 0]], ["dark", [250, 146, 55]]]) { // (a darker one by day, to be read on what is light)
    const page = await made.open("#vault=Music&view=albums", { colorScheme });
    const panel = await page.locator(".side").evaluate((one) => getComputedStyle(one).backgroundColor.match(/\d+/g).map(Number));
    assert.ok(contrast(orange, panel) >= 4.5, `${colorScheme}: ${contrast(orange, panel)}`);
    const looks = await page.locator(".side .many:visible").evaluateAll((all) => all.map((one) => {
      const { color, backgroundColor, fontWeight } = getComputedStyle(one);
      return { chosen: Boolean(one.closest("[aria-current]")), color, name: getComputedStyle(one.previousElementSibling).color, backgroundColor, bold: fontWeight >= 700 };
    }));
    assert.ok(looks.length > 5 && looks.filter(({ chosen }) => chosen).length === 1);
    for (const one of looks) {
      assert.deepEqual([one.backgroundColor, one.bold], ["rgba(0, 0, 0, 0)", true]);
      assert.equal(one.color, one.chosen ? one.name : `rgb(${orange.join(", ")})`); // (orange cannot be read on the blue of what is chosen)
    }
  }
});

test("so for spoken word, in a library", async () => {
  const page = await made.open("#vault=Radio");
  const all = await side(page);
  assert.equal(all.Shows, "4");
  assert.equal(all.Episodes, String(await page.evaluate(() => qaudio.page.store.count)));
  assert.equal(all.Playlists, "0");
  assert.equal(all.Years, String(await page.evaluate(() => new Set([...qaudio.page.store.date].map((day) => Math.floor(day / 10000)).filter(Boolean)).size)));
  await page.locator(".side .entry:visible", { hasText: "Stations" }).first().click();
  await headed(page, "Stations");
  assert.equal(String(await page.locator(".tile").count()), all.Stations);
  assert.deepEqual(page.complaints, []);
});

test("a playlist says how many songs are on it, now", async () => {
  const page = await made.open("#vault=Music");
  const seventies = await page.evaluate(() => qaudio.page.store.date.filter((day) => day >= 19700000 && day < 19800000).length);
  let all = await side(page);
  assert.equal(all.Quiet, seventies.toLocaleString("en-US"));
  assert.equal(all[LONG], "0"); // (what is on it is not here)
  assert.equal(all.Playlists, "2");
  const long = await page.locator(".side .entry", { hasText: LONG }).evaluate((one) => ({ cut: one.querySelector(".text").scrollWidth > one.querySelector(".text").clientWidth, title: one.title, side: one.closest(".side").getBoundingClientRect().right, many: one.querySelector(".many").getBoundingClientRect().right }));
  assert.ok(long.cut && long.title === LONG && long.many < long.side, JSON.stringify(long));

  await page.evaluate(() => {
    const { store } = qaudio.page;
    store.lists.make("Boat", { rows: store.order.slice(0, 3) });
    store.lists.make("Loved", { query: "plays:900000.." });
    store.lists.make("Wrong", { query: "nobody:knows" });
  });
  all = await side(page);
  assert.deepEqual([all.Boat, all.Loved, all.Wrong, all.Playlists], ["3", "0", undefined, "5"]); // (a query that cannot be read has no number)
  await page.evaluate(() => {
    const { store } = qaudio.page;
    store.lists.add(store.lists.named("Boat"), store.order.slice(5, 7));
  });
  assert.equal((await side(page)).Boat, "5");
  await page.locator(".side").getByText("Boat").click();
  await headed(page, "Boat");
  assert.equal(await page.locator(".side [aria-current]").getAttribute("title"), "Boat");
  await page.evaluate(() => {
    const { page } = qaudio;
    page.store.plays[page.store.order[0]] = 900000;
    page.store.search.forget("plays");
    page.countLists(page.store);
  });
  await page.waitForFunction(() => document.querySelector('[data-list="Loved"] .many').textContent === "1");
  await page.evaluate(() => qaudio.page.store.lists.drop(qaudio.page.store.lists.named("Loved")));
  assert.equal((await side(page)).Playlists, "4");
  assert.deepEqual(page.complaints, []);
});
