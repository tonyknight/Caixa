// The search box and the address, in a browser.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { library } from "./open.mjs";

let made;
before(async () => (made = await library()));
afterEach(() => made.tidy());
after(() => made?.close());

/** What the page shows: the query of the address, the parts in the box, and how many photos. */
const shown = (page) =>
  page.evaluate(() => ({
    q: qfoto.place.read(location.hash).q,
    tags: [...document.querySelectorAll(".tag .change")].map((tag) => tag.textContent),
    count: Number(document.querySelector(".count").textContent.replace(/\D/g, "")),
    rows: qfoto.gallery.grid.rows.length,
  }));
const until = (page, q) => page.waitForFunction((q) => qfoto.gallery.state.q === q, q);
const count = (page, q) => page.evaluate((q) => qfoto.gallery.search.find(qfoto.query.parse(q)).length, q);

test("the photos follow while a word is typed, and Enter makes it a part", async () => {
  const page = await made.open();
  const box = page.getByRole("combobox");
  await page.keyboard.press("/");
  assert.equal(await box.evaluate((input) => input === document.activeElement), true);
  await page.keyboard.type("beach");
  await until(page, "beach");
  const typed = await shown(page);
  assert.ok(typed.count > 0 && typed.count < 3000);
  assert.deepEqual(typed.tags, []);
  await page.keyboard.press("Enter");
  assert.deepEqual(await shown(page), { ...typed, tags: ["beach"] });
  await page.keyboard.type("kind:vid");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await until(page, "beach kind:video");
  assert.deepEqual((await shown(page)).tags, ["beach", "kind: video"]);
  assert.equal((await shown(page)).count, await count(page, "beach kind:video"));
  // Going back takes one part away at a time, not one key at a time.
  await page.goBack();
  await until(page, "beach");
  assert.deepEqual(await shown(page), { ...typed, tags: ["beach"] });
  await page.goBack();
  await until(page, "");
  assert.equal((await shown(page)).count, 3000);
  await page.goForward();
  await until(page, "beach");
  assert.deepEqual(page.complaints, []);
});

test("each part can be taken away, or changed", async () => {
  const page = await made.open("#q=beach+date:2000..2020+-kind:video");
  assert.deepEqual((await shown(page)).tags, ["beach", "date: 2000..2020", "not kind: video"]);
  await page.getByRole("button", { name: "Remove date:2000..2020" }).click();
  await until(page, "beach -kind:video");
  assert.equal((await shown(page)).count, await count(page, "beach -kind:video"));
  await page.getByRole("button", { name: "not kind: video" }).click();
  const box = page.getByRole("combobox");
  assert.equal(await box.inputValue(), "-kind:video");
  await box.fill("-kind:photo");
  await box.press("Enter");
  await until(page, "beach -kind:photo");
  await box.press("Backspace"); // the last part comes back to be changed
  assert.equal(await box.inputValue(), "-kind:photo");
  await box.fill("");
  await until(page, "beach");
  await page.getByRole("button", { name: "Show all photos" }).first().click();
  await until(page, "");
  assert.equal((await shown(page)).count, 3000);
  assert.deepEqual(page.complaints, []);
});

test("fields and values are suggested", async () => {
  const page = await made.open();
  const box = page.getByRole("combobox");
  await box.click();
  const options = page.getByRole("option");
  assert.match((await options.allTextContents())[0], /^person:/);
  await box.fill("pers");
  await options.first().click();
  assert.equal(await box.inputValue(), "person:");
  const first = options.first();
  const name = await first.locator(".text").textContent();
  const n = Number((await first.locator(".n").textContent()).replace(/\D/g, ""));
  await first.click();
  assert.deepEqual((await shown(page)).tags, [`person: ${name}`]);
  assert.equal((await shown(page)).count, n);
  await box.press("Escape");
  assert.equal(await options.count(), 0);
  assert.deepEqual(page.complaints, []);
});

test("what cannot be read is said, and the photos stay", async () => {
  const page = await made.open("#q=beach");
  const before = await shown(page);
  const box = page.getByRole("combobox");
  await box.fill("date:209x");
  await box.press("Enter");
  const wrong = page.locator(".wrong");
  await wrong.waitFor();
  assert.match(await wrong.textContent(), /^209x: A date is written/);
  assert.equal(await box.getAttribute("aria-invalid"), "true");
  assert.equal((await shown(page)).rows, before.rows);
  await box.fill("date:2019");
  await box.press("Enter");
  await until(page, "beach date:2019");
  assert.equal(await wrong.isVisible(), false);
  // Nor is an address that cannot be read: everything is shown, and what is wrong.
  const other = await made.open("#q=nofield:x&photo=zz");
  assert.equal((await shown(other)).count, 3000);
  assert.match(await other.locator(".wrong").textContent(), /nofield/);
  assert.deepEqual([...page.complaints, ...other.complaints], []);
});

test("nothing found is said, with a way back", async () => {
  const page = await made.open("#q=zzzz");
  await page.getByText("No photos match.").waitFor();
  assert.equal((await shown(page)).count, 0);
  await page.getByRole("main").getByRole("button", { name: "Show all photos" }).click();
  await until(page, "");
  assert.equal(await page.getByText("No photos match.").isVisible(), false);
  assert.deepEqual(page.complaints, []);
});

test("reloading and opening the address again show the same photos, in the same order", async () => {
  const page = await made.open();
  const newest = await page.evaluate(() => [...qfoto.gallery.grid.rows]);
  await page.getByRole("button", { name: "Newest first" }).click();
  await page.waitForFunction(() => location.hash.includes("order=oldest"));
  const box = page.getByRole("combobox");
  await box.fill('person:"Ana Silva",Nobody -"the beach" date:1990..');
  await box.press("Enter");
  const rows = (page) => page.evaluate(() => [...qfoto.gallery.grid.rows]);
  const seen = await rows(page);
  assert.ok(seen.length > 0 && seen.length < 3000);
  await page.reload();
  await page.waitForFunction(() => window.qfoto?.gallery);
  assert.deepEqual(await rows(page), seen);
  const again = await made.open(new URL(page.url()).hash);
  assert.deepEqual(await rows(again), seen);
  assert.deepEqual(seen, newest.filter((row) => seen.includes(row)).reverse());
  // A link as another page would write it, by hand and by a program.
  const byHand = await made.open('#q=person:"Ana Silva"');
  const encoded = await made.open(`#q=${encodeURIComponent('person:"Ana Silva"')}`);
  assert.deepEqual(await rows(byHand), await rows(encoded));
  assert.equal((await rows(byHand)).length, await count(page, 'person:"Ana Silva"'));
  assert.deepEqual([...page.complaints, ...again.complaints, ...byHand.complaints, ...encoded.complaints], []);
});

test("going back returns to where the photos were", async () => {
  const page = await made.open();
  await page.evaluate(() => qfoto.gallery.grid.scrollTo(20000));
  await page.waitForTimeout(100);
  const y = await page.evaluate(() => qfoto.gallery.grid.y);
  const box = page.getByRole("combobox");
  await box.fill("beach");
  await box.press("Enter");
  await until(page, "beach");
  assert.equal(await page.evaluate(() => qfoto.gallery.grid.y), 0);
  await page.goBack();
  await until(page, "");
  await page.waitForTimeout(100);
  assert.ok(Math.abs((await page.evaluate(() => qfoto.gallery.grid.y)) - y) < 2);
  assert.deepEqual(page.complaints, []);
});
