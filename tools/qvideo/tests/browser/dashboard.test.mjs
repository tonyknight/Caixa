// The first page of a vault of entertainment: what there is, year by year, who was watched most; and where all of it leads.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { shows, vault } from "./open.mjs";

let made;
before(async () => (made = await vault()));
after(() => made?.close());
afterEach(() => made?.tidy());

const heads = (page) => page.locator(".middle h2").evaluateAll((all) => all.map((one) => one.firstChild.textContent));
const figure = (page, name) => page.locator(".figure").filter({ has: page.getByText(name, { exact: true }) });
const facts = (page) => page.locator(".top p.quiet").last().textContent();
const back = async (page) => {
  await page.goBack();
  await page.locator(".figures").waitFor();
};
/** What the vault says itself, counted another way. */
const counted = (page) => page.evaluate(() => {
  const { store } = qvideo.page;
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
  const page = await made.open();
  const { by, plays, never } = await counted(page);
  const years = Object.keys(by);
  assert.deepEqual(await heads(page), ["Watched lately", "Videos by year", "Top artists", "Top genres", "Watched most", "Artists"]);
  assert.equal(await figure(page, "Years").locator(".said").textContent(), `${years[0]}–${years.at(-1)}`);
  assert.equal(await figure(page, "Watched").locator(".said").textContent(), `${plays.toLocaleString("en-US")} times`);
  assert.equal(await figure(page, "Never watched").locator(".said").textContent(), never.toLocaleString("en-US"));
  assert.equal(await figure(page, "Files").locator(".said").textContent(), "MP4");
  await figure(page, "Never watched").getByRole("link").click();
  await page.waitForFunction(() => qvideo.page.state.q === "plays:0");
  assert.equal((await facts(page)).split(" ")[0], never.toLocaleString("en-US"));
  await back(page);
  const added = await figure(page, "Last added").getByRole("link").textContent();
  await figure(page, "Last added").getByRole("link").click();
  await page.waitForFunction(() => qvideo.page.state.q?.startsWith("added:"));
  assert.ok(added.startsWith((await facts(page)).split(" · ")[0]), added);
  await back(page);
  await figure(page, "Years").getByRole("link").click();
  await page.waitForFunction(() => /^\d{3}0s$/.test(document.querySelector("h1").textContent));
  assert.deepEqual(page.complaints, []);
});

test("a bar for each year: the mouse and the arrows tell the number, and a click leads there", async () => {
  const page = await made.open();
  const { by } = await counted(page);
  const bars = page.locator(".bars .col");
  const said = (many) => `${many} ${many === 1 ? "video" : "videos"}`;
  assert.deepEqual(await bars.evaluateAll((all) => all.map((one) => one.getAttribute("aria-label"))), Object.entries(by).map(([year, many]) => `${year}: ${said(many)}`));
  await bars.nth(3).hover();
  assert.equal(await page.locator(".tip").textContent(), `${said(Object.values(by)[3])} ${Object.keys(by)[3]}`);
  await page.mouse.move(400, 5);
  assert.equal(await page.locator(".tip").isVisible(), false);
  assert.equal(await page.locator('.bars .col[tabindex="0"]').count(), 1); // one stop for the Tab key
  await page.locator('.bars .col[tabindex="0"]').focus();
  for (const key of ["Home", "ArrowRight", "ArrowRight"]) await page.keyboard.press(key);
  const [year, many] = Object.entries(by)[2];
  assert.equal(await page.locator(".tip").textContent(), `${said(many)} ${year}`);
  await page.keyboard.press("Enter");
  await shows(page, year);
  assert.equal((await facts(page)).split(" ")[0], String(many));
  await back(page);
  const decade = await page.locator(".bars a.when").nth(1).textContent();
  await page.locator(".bars a.when").nth(1).click();
  await shows(page, decade);
  assert.deepEqual(page.complaints, []);
});

test("the top ten by plays, else by videos, and each leads to its page", async () => {
  const page = await made.open();
  const card = (name) => page.locator(".card").filter({ has: page.getByRole("heading", { name }) });
  const { artists } = await counted(page);
  const most = Object.values(artists).sort((a, b) => b - a).slice(0, 10);
  assert.deepEqual(await card("Top artists").locator(".n").allTextContents(), most.map((many) => many.toLocaleString("en-US")));
  assert.equal(await card("Top artists").locator("h2 .quiet").textContent(), "by plays");
  const [name] = await card("Top artists").locator(".name").allTextContents();
  await card("Top artists").getByRole("link").first().click();
  await shows(page, name);
  await back(page);
  const genre = await card("Top genres").locator(".name").first().textContent();
  await card("Top genres").getByRole("link").first().click();
  await shows(page, genre);
  await back(page);
  const shelf = page.getByRole("group", { name: "Watched most" });
  assert.ok((await shelf.locator(".clip").count()) >= 3);
  const [first] = await shelf.locator(".clip .name").allTextContents();
  await shelf.locator(".clip").first().click(); // (it plays, and the others of the shelf after it)
  await shows(page, first);
  assert.ok((await page.evaluate(() => qvideo.page.queue.size)) >= 5);
  await page.goto(made.address);

  // Where nobody knows what was watched.
  await page.evaluate(() => {
    const { store } = qvideo.page;
    for (const what of [store.plays, store.last]) what.fill(0);
    store.told.clear();
    qvideo.page.follow(true);
  });
  assert.deepEqual(await heads(page), ["Videos by year", "Top artists", "Top genres", "Artists"]);
  assert.equal(await card("Top artists").locator("h2 .quiet").textContent(), "by videos");
  assert.deepEqual(await page.locator(".figure > p:first-child").allTextContents(), ["Years", "Last added", "Files"]);
  assert.deepEqual(page.complaints, []);
});

test("nothing is cut off on a telephone, and a vault with little says little", async () => {
  const page = await made.open("", { viewport: { width: 360, height: 740 } });
  const wrong = await page.locator(".figures *, .card *").evaluateAll((all) => all.filter((one) => one.checkVisibility({ visibilityProperty: true }) && !one.matches(".name, .tip, .tip *, .col, .col span") && (one.scrollWidth > one.clientWidth + 1 && one.clientWidth > 0 || one.getBoundingClientRect().right > innerWidth)).map((one) => `${one.className} ${one.textContent.slice(0, 40)}`));
  assert.deepEqual(wrong, []);
  const when = await page.locator(".when").evaluateAll((all) => all.filter((one) => one.checkVisibility({ visibilityProperty: true })).map((one) => one.getBoundingClientRect()).map(({ left, right }) => [left, right]));
  for (const [k, [left]] of when.entries()) if (k) assert.ok(left > when[k - 1][1], "the decades run into each other");
  const small = await vault({ videos: 12 });
  try {
    const few = await small.open();
    await few.evaluate(() => {
      const { store } = qvideo.page;
      store.date.fill(19760000);
      for (const what of [store.plays, store.last]) what.fill(0);
      store.told.clear();
      qvideo.page.follow(true);
    });
    assert.equal(await figure(few, "Years").locator(".said").textContent(), "1976");
    assert.equal(await few.locator(".bars").count(), 0);
    assert.ok((await heads(few)).includes("Artists"));
    assert.deepEqual([...page.complaints, ...few.complaints], []);
  } finally {
    await small.close();
  }
});
