// The first page: what there is, year by year, who and what was played most; and where all of it leads.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { library, vault } from "./open.mjs";

let made;
before(async () => (made = await library({ recordings: 1500, artists: 60, episodes: 120, shows: 4, long: 60 })));
after(() => made?.close());
afterEach(() => made?.tidy());

const heads = (page) => page.locator(".middle h2").evaluateAll((all) => all.map((one) => one.firstChild.textContent));
const figure = (page, name) => page.locator(".figure").filter({ has: page.getByText(name, { exact: true }) });
const headed = (page, text) => page.waitForFunction((text) => document.querySelector("h1")?.textContent === text, text);
const facts = (page) => page.locator(".top p.quiet").last().textContent();
const back = async (page) => {
  await page.goBack();
  await page.locator(".figures").waitFor();
};
/** What the vault says itself, counted another way. */
const counted = (page) => page.evaluate(() => {
  const { store } = qaudio.page;
  const rows = [...store.order];
  const by = {};
  for (const row of rows) {
    const year = Math.floor(store.date[row] / 10000);
    if (year) by[year] = (by[year] ?? 0) + 1;
  }
  const artists = {};
  for (const row of rows) for (const name of store.who(row, "artist")) artists[store.names.name[name]] = (artists[store.names.name[name]] ?? 0) + store.plays[row];
  return { by, artists, plays: rows.reduce((all, row) => all + store.plays[row], 0), never: rows.filter((row) => !store.plays[row]).length, count: store.count };
});

test("the figures say what is there, and lead to it", async () => {
  const page = await made.open("#vault=Music");
  const { by, plays, never, count } = await counted(page);
  const years = Object.keys(by);
  const parts = await heads(page);
  assert.deepEqual(parts, ["Played lately", "Songs by year", "Top artists", "Top albums", "Top genres", "Played most", "New", "Artists"]);
  assert.equal(await figure(page, "Years").locator(".said").textContent(), `${years[0]}–${years.at(-1)}`);
  assert.equal(await figure(page, "Played").locator(".said").textContent(), `${plays.toLocaleString("en-US")} times`);
  assert.equal(await figure(page, "Never played").locator(".said").textContent(), never.toLocaleString("en-US"));
  assert.equal(await figure(page, "Files").locator(".said").textContent(), "MP3");
  await figure(page, "Never played").getByRole("link").click();
  await page.waitForFunction(() => qaudio.page.state.q === "plays:0");
  assert.equal((await facts(page)).split(" ")[0], never.toLocaleString("en-US"));
  await back(page);
  const added = await figure(page, "Last added").getByRole("link").textContent();
  await figure(page, "Last added").getByRole("link").click();
  await page.waitForFunction(() => qaudio.page.state.q?.startsWith("added:"));
  assert.ok(added.startsWith((await facts(page)).split(" · ")[0]), added);
  await back(page);
  await figure(page, "Years").getByRole("link").click();
  await page.waitForFunction(() => /^\d{3}0s$/.test(document.querySelector("h1").textContent));
  assert.ok(count > never);
  assert.deepEqual(page.complaints, []);
});

test("a bar for each year: the mouse and the arrows tell the number, and a click leads there", async () => {
  const page = await made.open("#vault=Music");
  const { by } = await counted(page);
  const bars = page.locator(".bars .col");
  assert.deepEqual(await bars.evaluateAll((all) => all.map((one) => one.getAttribute("aria-label"))), Object.entries(by).map(([year, many]) => `${year}: ${many} ${many === 1 ? "song" : "songs"}`));
  const highest = Object.entries(by).sort((a, b) => b[1] - a[1])[0];
  assert.equal(await page.locator(".bars b").textContent(), String(highest[1]));
  await bars.nth(3).hover();
  assert.equal(await page.locator(".tip").textContent(), `${Object.values(by)[3]} songs ${Object.keys(by)[3]}`);
  await page.mouse.move(400, 5);
  assert.equal(await page.locator(".tip").isVisible(), false);

  assert.equal(await page.locator('.bars .col[tabindex="0"]').count(), 1); // one stop for the Tab key
  await page.locator('.bars .col[tabindex="0"]').focus();
  await page.keyboard.press("Home");
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  const [year, many] = Object.entries(by)[2];
  assert.equal(await page.locator(".tip").textContent(), `${many} songs ${year}`);
  assert.equal(await page.evaluate(() => qaudio.page.player.time), 0); // (the arrows are the chart's here)
  await page.keyboard.press("Enter");
  await headed(page, year);
  assert.equal((await facts(page)).split(" ")[0], String(many));
  await back(page);
  const decade = await page.locator(".bars a.when").nth(1).textContent();
  await page.locator(".bars a.when").nth(1).click();
  await headed(page, decade);
  assert.deepEqual(page.complaints, []);
});

test("the top ten by plays, else by songs, and each leads to its page", async () => {
  const page = await made.open("#vault=Music");
  const card = (name) => page.locator(".card").filter({ has: page.getByRole("heading", { name }) });
  const { artists } = await counted(page);
  const most = Object.values(artists).sort((a, b) => b - a).slice(0, 10);
  assert.deepEqual(await card("Top artists").locator(".n").allTextContents(), most.map((many) => many.toLocaleString("en-US")));
  assert.equal(await card("Top artists").locator("h2 .quiet").textContent(), "by plays");
  const [name] = await card("Top artists").locator(".name").allTextContents();
  assert.equal(artists[name], most[0]);
  assert.equal(await card("Top artists").getByRole("link").first().getAttribute("aria-label"), `${name}, ${most[0].toLocaleString("en-US")} plays`);
  await card("Top artists").getByRole("link").first().click();
  await headed(page, name);
  await back(page);
  const album = await card("Top albums").locator(".name").nth(1).textContent();
  await card("Top albums").getByRole("link").nth(1).click();
  await headed(page, album);
  await back(page);
  const genre = await card("Top genres").locator(".name").first().textContent();
  await card("Top genres").getByRole("link").first().click();
  await headed(page, genre);
  await back(page);
  const list = page.getByRole("grid", { name: "Played most" });
  assert.equal(await list.getAttribute("aria-rowcount"), "10");
  const plays = (await list.locator(".song[id] .plays").allTextContents()).map(Number);
  assert.deepEqual(plays, [...plays].sort((a, b) => b - a));

  // Where nobody knows what was played.
  await page.evaluate(() => {
    const { store } = qaudio.page;
    store.plays.fill(0);
    store.told.delete("plays");
    qaudio.page.follow(true);
  });
  assert.deepEqual((await heads(page)).slice(0, 4), ["Played lately", "Songs by year", "Top artists", "Top genres"]);
  assert.equal(await card("Top artists").locator("h2 .quiet").textContent(), "by songs");
  assert.deepEqual(await page.locator(".figure > p:first-child").allTextContents(), ["Years", "Last added", "Files"]);
  assert.deepEqual(page.complaints, []);
});

test("for spoken word: what was begun first, then shows, episodes and stations", async () => {
  const page = await made.open("#vault=Radio");
  assert.deepEqual((await heads(page)).slice(0, 4), ["Go on", "Episodes by year", "Top shows", "Top stations"]);
  const said = await page.evaluate(() => [qaudio.page.store.heard.filter(Boolean).length, qaudio.page.store.count]);
  assert.equal(await figure(page, "Heard").locator(".said").textContent(), `${said[0]} of ${said[1]}`);
  const without = await page.evaluate(() => qaudio.page.store.date.filter((day) => day < 10000).length);
  await page.getByRole("link", { name: `${without} without a year` }).click();
  await page.waitForFunction(() => qaudio.page.state.q === "missing:year");
  assert.equal((await facts(page)).split(" ")[0], String(without));
  assert.deepEqual(page.complaints, []);
});

test("nothing is cut off on a telephone, and a vault with little says little", async () => {
  const page = await made.open("#vault=Music", { viewport: { width: 360, height: 740 } });
  const wrong = await page.locator(".figures *, .card *").evaluateAll((all) => all.filter((one) => one.checkVisibility({ visibilityProperty: true }) && !one.matches(".name, .tip, .tip *, .col, .col span") && (one.scrollWidth > one.clientWidth + 1 && one.clientWidth > 0 || one.getBoundingClientRect().right > innerWidth)).map((one) => `${one.className} ${one.textContent.slice(0, 40)}`));
  assert.deepEqual(wrong, []);
  const when = await page.locator(".when").evaluateAll((all) => all.filter((one) => one.checkVisibility({ visibilityProperty: true })).map((one) => one.getBoundingClientRect()).map(({ left, right }) => [left, right]));
  for (const [k, [left]] of when.entries()) if (k) assert.ok(left > when[k - 1][1], "the decades run into each other");
  assert.deepEqual(page.complaints, []);
  const small = await vault({ recordings: 12, artists: 4 });
  try {
    const page = await small.open();
    await page.evaluate(() => {
      const { store } = qaudio.page;
      store.date.fill(19760000);
      for (const what of [store.plays, store.last]) what.fill(0);
      store.told.clear();
      qaudio.page.follow(true);
    });
    assert.equal(await figure(page, "Years").locator(".said").textContent(), "1976");
    assert.equal(await page.locator(".bars").count(), 0);
    assert.ok(await page.locator(".figure").count() >= 2);
    assert.ok((await heads(page)).includes("Artists"));
    assert.deepEqual(page.complaints, []);
  } finally {
    await small.close();
  }
});
