// Going through the vault: the first page, genres, decades, orders, letters and the three columns.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault()));
after(() => made?.close());
afterEach(async () => made?.tidy());

const headed = (page, text) => page.waitForFunction((text) => document.querySelector("h1")?.textContent === text, text);
const facts = (page) => page.locator(".top p.quiet").last().textContent();
const query = (page) => page.evaluate(() => qaudio.page.state.q);
/** How many a query finds. */
const count = (page, text) => page.evaluate((text) => qaudio.page.store.search.find(qaudio.query.parse(text)).length, text);

test("the first page has everyone, what was played lately, and what is new", async () => {
  const page = await made.open();
  await headed(page, "Music");
  assert.match(await facts(page), /^\d+ artists · \d+ albums · 2,000 songs · /);
  assert.deepEqual([0, -2, -1].map(((all) => (k) => all.at(k))(await page.locator(".middle h2").allTextContents())), ["Played lately", "New", "Artists"]);
  await page.evaluate(() => {
    const { store } = qaudio.page;
    for (const row of store.inAlbum.of(7)) store.added[row] = 20991231;
    qaudio.page.follow(true);
  });
  await page.getByLabel("New", { exact: true }).evaluate((one) => one.scrollIntoView());
  assert.equal(await page.getByLabel("New", { exact: true }).locator(".tile").first().locator(".name").textContent(), await page.evaluate(() => qaudio.page.store.albums.title[7]));
  assert.equal(await page.locator(".entry[aria-current] .text").textContent(), "Home");
});

test("from the genres to one, its artists, albums and songs, and on", async () => {
  const page = await made.open("#view=genres");
  await headed(page, "Genres");
  const [name, songs] = await page.locator(".tile").nth(3).locator("span:not(.picture)").allTextContents();
  await page.locator(".tile").nth(3).click();
  await headed(page, name);
  assert.equal(await facts(page).then((said) => said.split(" · ")[0]), songs);
  assert.deepEqual(await page.locator(".middle h2").evaluateAll((all) => all.map((one) => one.firstChild.textContent)), ["Artists", "Albums", "Songs"]);
  assert.equal(`${await page.locator(".list").getAttribute("aria-rowcount")} songs`, songs);
  await page.getByRole("link", { name: "All albums" }).click();
  await headed(page, "Albums");
  const albums = await page.evaluate(() => new Set([...qaudio.page.rows(qaudio.page.store, qaudio.page.state)].map((row) => qaudio.page.store.album[row])).size);
  assert.equal(await facts(page), `${albums} albums`);
  await page.goBack();
  await headed(page, name);
  await page.locator(".rows .song .year a").first().click();
  await page.locator(".years").waitFor();
  assert.match(await page.locator("h1").textContent(), /^\d{4}$/);
  assert.deepEqual(page.complaints, []);
});

test("from the decades to one, and to its years", async () => {
  const page = await made.open("#view=decades");
  await headed(page, "Decades");
  const all = await page.locator(".tile .name").allTextContents();
  assert.deepEqual(all, [...all].sort());
  await page.locator(".tile", { hasText: "1980s" }).click();
  await headed(page, "1980s");
  assert.deepEqual(await page.locator(".years [aria-current]").allTextContents(), ["1980s"]);
  assert.equal((await facts(page)).split(" ")[0], String(await count(page, "year:1980..1989")));
  await page.locator(".years a", { hasText: "1984" }).click();
  await headed(page, "1984");
  assert.deepEqual(await page.locator(".years [aria-current]").allTextContents(), ["1984"]);
});

test("a click on a column sorts by it, another the other way round, a third not at all", async () => {
  const page = await made.open("#view=songs");
  const first = () => page.locator(".rows .song .name").first().textContent();
  const all = await page.evaluate(() => [...qaudio.page.store.order].map((row) => qaudio.page.store.title(row)).sort((a, b) => (a.toLowerCase() < b.toLowerCase() ? -1 : 1)));
  const unsorted = await first();
  const title = page.getByRole("button", { name: "Title", exact: true });
  await title.click();
  await page.locator('[aria-sort="ascending"]').waitFor();
  assert.equal(await first(), all[0]);
  await title.press("Enter");
  await page.locator('[aria-sort="descending"]').waitFor();
  assert.ok(await title.evaluate((one) => one === document.activeElement)); // for who has only keys
  assert.equal(await first(), all.at(-1));
  await title.press("Enter");
  await page.locator("[aria-sort]").waitFor({ state: "detached" });
  assert.equal(await first(), unsorted);
  await page.goBack();
  await page.locator('[aria-sort="descending"]').waitFor();
});

test("a letter jumps to where it begins", async () => {
  const page = await made.open("#view=artists");
  await page.getByRole("button", { name: "M", exact: true }).click();
  const seen = await page.evaluate(() => {
    const { top } = document.querySelector(".middle").getBoundingClientRect();
    const line = [...document.querySelectorAll(".tiles .line")].find((one) => one.getBoundingClientRect().top >= top);
    return [...line.querySelectorAll(".name")].map((one) => one.textContent.replace(/^The /, "")[0]);
  });
  assert.ok(seen.includes("M"), seen);
  await page.goto(`${made.address}#view=songs&sort=title`);
  await page.locator('[aria-sort="ascending"]').waitFor();
  await page.getByRole("button", { name: "S", exact: true }).click();
  const { names, line } = await page.evaluate(() => {
    const beneath = document.querySelector(".heads").getBoundingClientRect().bottom;
    const line = [...document.querySelectorAll(".rows .song")].find((one) => one.getBoundingClientRect().bottom > beneath + 10);
    return { names: [line.querySelector(".name").textContent, line.previousElementSibling.querySelector(".name").textContent], line: line.id };
  });
  assert.ok(names[0][0] === "S" && names[1][0] < "S", `${names} at ${line}`);
  await page.goto(`${made.address}#view=songs&sort=length`);
  await page.locator(".jumps").waitFor({ state: "hidden" }); // no letters there
});

test("three columns, each of which narrows the next", async () => {
  const page = await made.open("#view=songs");
  await page.getByRole("button", { name: "Columns" }).click();
  const column = (name) => page.getByRole("listbox", { name });
  const all = (name) => column(name).locator(".option").first().textContent();
  assert.match(await all("Genres"), /^All \d+ genres$/);
  const artists = await all("Artists");
  await column("Genres").locator(".option").nth(2).click();
  await page.waitForFunction(() => qaudio.page.state.q);
  assert.match(await query(page), /^genre:\w+$/);
  assert.notEqual(await all("Artists"), artists);
  const [name, songs] = await column("Artists").locator(".option").nth(1).locator("span").allTextContents();
  await column("Artists").locator(".option").nth(1).click();
  await page.waitForFunction(() => qaudio.page.state.q.includes("artist:"));
  assert.equal((await facts(page)).split(" ")[0], songs);
  assert.equal(await column("Artists").locator("[aria-selected=true] .text").textContent(), name);

  // several, with the keys alone
  await column("Genres").focus();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Control+Enter");
  await page.waitForFunction(() => /^genre:\w+,\w+$/.test(qaudio.page.state.q));
  assert.equal(await column("Genres").locator("[aria-selected=true]").count(), 2);
  assert.equal((await facts(page)).split(" ")[0].replace(",", ""), String(await count(page, await query(page))));
  await page.goBack();
  await page.waitForFunction(() => qaudio.page.state.q.includes("artist:"));

  // they are there again the next time
  await page.reload();
  await column("Genres").waitFor();
  await page.getByRole("button", { name: "Columns" }).click();
  await column("Genres").waitFor({ state: "detached" });
  assert.deepEqual(page.complaints, []);
});

test("going from page to page, the music plays on", async () => {
  const page = await made.open("#view=songs");
  await page.evaluate(() => (qaudio.page.play(qaudio.page.store, qaudio.page.store.order), qaudio.page.queue.repeat = "one"));
  await page.waitForFunction(() => qaudio.page.player.time > 0.2);
  const at = await page.evaluate(() => qaudio.page.player.time);
  for (const hash of ["#view=genres", "#q=year:1975", "#view=albums&sort=title"]) {
    await page.evaluate((hash) => (location.hash = hash), hash);
    await page.waitForTimeout(50);
  }
  await page.goBack();
  await headed(page, "1975");
  await page.goForward();
  await headed(page, "Albums");
  assert.ok(await page.evaluate((at) => qaudio.page.player.playing && qaudio.page.player.time > at, at));
});
