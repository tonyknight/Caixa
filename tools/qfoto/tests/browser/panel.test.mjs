// The left panel in a browser.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { library } from "./open.mjs";

let made;
before(async () => (made = await library()));
afterEach(() => made.tidy());
after(() => made?.close());

const number = (text) => Number(text.replace(/\D/g, ""));
const total = async (page) => number(await page.locator(".count").textContent());
const until = (page, q) => page.waitForFunction((q) => qfoto.gallery.state.q === q && qfoto.gallery.panel.parts === qfoto.gallery.parts, q);
/** The number of an entry that counts the photos shown. */
const n = (entry) => entry.locator(".n").evaluate((one) => Number(one.firstChild.textContent.replace(/\D/g, "")));

test("each entry finds as many photos as it says, and writes the query", async () => {
  const page = await made.open();
  const nav = page.getByRole("navigation", { name: "Narrow down" });
  for (const title of ["Dates", "People", "Tags", "Places", "Cameras", "Photos and videos"]) {
    const section = nav.getByRole("region", { name: title });
    const entry = section.getByRole("link").first();
    const [name, expected] = [await entry.locator(".name").textContent(), await n(entry)];
    await entry.click();
    await page.waitForFunction(() => qfoto.gallery.parts.length === 1);
    assert.equal(await total(page), expected, `${title}: ${name}`);
    await page.waitForFunction(() => qfoto.gallery.panel.parts === qfoto.gallery.parts);
    assert.equal(await section.locator('[aria-current="true"] .name').textContent(), name);
    await nav.getByRole("link", { name: /^All photos/ }).click();
    await until(page, "");
  }
  assert.deepEqual(page.complaints, []);
});

test("a click with Command or Control adds to the query, and counts follow it", async () => {
  const page = await made.open();
  const nav = page.getByRole("navigation", { name: "Narrow down" });
  const people = nav.getByRole("region", { name: "People" }).getByRole("link");
  await people.nth(0).click();
  await page.waitForFunction(() => qfoto.gallery.panel.parts?.length === 1);
  const second = people.nth(1);
  const [both, all] = (await second.locator(".n").textContent()).split("/").map(number);
  assert.ok(both < all, "of those shown, and of the library");
  const videos = nav.getByRole("region", { name: "Photos and videos" }).getByRole("link").first();
  const expected = await n(videos);
  await videos.click({ modifiers: ["ControlOrMeta"] });
  await page.waitForFunction(() => qfoto.gallery.panel.parts?.length === 2);
  assert.equal(await total(page), expected);
  assert.equal(await page.locator(".tag").count(), 2);
  // The counts of every year together are the photos shown.
  const years = await page.evaluate(() => {
    const { panel } = qfoto.gallery;
    return panel.dates().reduce((sum, year) => sum + year.n, 0);
  });
  assert.equal(years, expected);
  assert.deepEqual(page.complaints, []);
});

test("tags, places, cameras and years open to what is beneath them", async () => {
  const page = await made.open();
  const nav = page.getByRole("navigation", { name: "Narrow down" });
  for (const title of ["Dates", "Tags", "Places", "Cameras"]) {
    const section = nav.getByRole("region", { name: title });
    const more = section.getByRole("button", { name: /^What is in/ }).first();
    const before = await section.getByRole("link").count();
    await more.click();
    assert.ok((await section.getByRole("link").count()) > before, title);
    const child = section.locator("ul ul").getByRole("link").first();
    const expected = await n(child);
    await child.click();
    await page.waitForFunction(() => qfoto.gallery.panel.parts?.length === 1);
    assert.equal(await total(page), expected, await child.textContent());
    assert.equal(await child.isVisible(), true); // it stays open
    await nav.getByRole("link", { name: /^All photos/ }).click();
    await until(page, "");
  }
  assert.deepEqual(page.complaints, []);
});

test("sections fold, long ones open whole, and the gallery remembers what is folded and hidden", async () => {
  const page = await made.open();
  const nav = page.getByRole("navigation", { name: "Narrow down" });
  const people = nav.getByRole("region", { name: "People" });
  const few = await people.getByRole("link").count();
  await people.getByRole("button", { name: /^Show all/ }).click();
  assert.ok((await people.getByRole("link").count()) > few);
  const names = await people.locator(".name").allTextContents();
  assert.deepEqual(names, names.toSorted((a, b) => a.localeCompare(b)));
  await people.getByRole("button", { name: "People" }).click();
  assert.equal(await people.getByRole("link").count(), 0);
  await page.reload();
  await page.waitForFunction(() => window.qfoto?.gallery?.panel.rows);
  assert.equal(await people.getByRole("link").count(), 0);
  await people.getByRole("button", { name: "People" }).click();
  assert.equal(await people.getByRole("link").count(), few);
  const width = () => page.evaluate(() => document.querySelector(".grid").clientWidth);
  const narrow = await width();
  await page.getByRole("button", { name: "The panel on the left" }).click();
  assert.equal(await nav.isVisible(), false);
  assert.ok((await width()) > narrow + 200);
  await page.reload();
  await page.waitForFunction(() => window.qfoto?.gallery);
  assert.equal(await nav.isVisible(), false);
  await page.getByRole("button", { name: "The panel on the left" }).click();
  assert.equal(await nav.isVisible(), true);
  assert.deepEqual(page.complaints, []);
});

test("a section with nothing in it is not shown, and undated photos have their entry", async () => {
  const page = await made.open();
  const sections = () => page.evaluate(() => [...document.querySelectorAll(".left section")].map((one) => one.getAttribute("aria-label")));
  assert.deepEqual(await sections(), ["Smart albums", "Albums", "Dates", "People", "Tags", "Places", "Cameras", "Photos and videos"]);
  await page.getByRole("region", { name: "Dates" }).getByRole("button", { name: /^Show all/ }).click();
  const undated = page.getByRole("link", { name: /^Undated/ });
  const expected = await n(undated);
  await undated.click();
  await until(page, "missing:date");
  assert.equal(await total(page), expected);
  // A library without people, tags or cameras.
  await page.evaluate(() => {
    const { panel, store } = qfoto.gallery;
    const trees = new qfoto.Trees({ ...store, byDate: store.byDate, people: { list: [] }, paths: { list: [] }, cameras: { list: [] }, places: store.places });
    panel.trees = trees;
    panel.counts.clear();
    panel.draw();
  });
  assert.deepEqual(await sections(), ["Smart albums", "Albums", "Dates", "Places", "Photos and videos"]);
  assert.deepEqual(page.complaints, []);
});

test("the page fits any window", async () => {
  for (const width of [360, 640, 700, 821, 900, 1024]) {
    const page = await made.open("#q=beach", { viewport: { width, height: 600 } });
    const wide = await page.evaluate(() => [document.querySelector(".page").scrollWidth, document.querySelector(".bar").scrollWidth]);
    assert.ok(Math.max(...wide) <= width, `${wide} in ${width}`);
    await made.tidy();
  }
});
