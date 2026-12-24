// Smart albums and albums in the left panel, in a browser.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { python } from "../gallery/load.mjs";
import { library } from "./open.mjs";

const MAKE = `
import sys
from qfoto import album_changes as change
from qfoto.library import Library
with Library.open(sys.argv[1]) as library:
    find = lambda what: [id for (id,) in library.database.execute(f"SELECT photo_id FROM cx_photo WHERE {what}")]
    change.make(library, "smart", "Ana by the river", query='person:"Ana Silva" river')
    change.make(library, "smart", "Broken", query="date:never")
    _, trips = change.make(library, "folder", "Trips", about="Where we went")
    change.make(library, "smart", "Portugal", query="place:Portugal", folder=trips)
    change.make(library, "album", "Lisbon 2023", photos=find("cx_city = 'Lisbon'"), folder=trips)
    change.make(library, "album", "The best", photos=find("cx_caption = 'The family by the river'"))
`;

let made;
before(async () => {
  made = await library({ family: true });
  python("-c", MAKE, made.root);
});
afterEach(() => made.tidy());
after(() => made?.close());

const words = (page, name) => page.getByRole("region", { name, exact: true }).evaluate((section) => [...section.querySelectorAll(".entry")].map((entry) => entry.innerText.replace(/\s+/g, " ").trim()));

test("smart albums come first, then albums, in their folders", async () => {
  const page = await made.open();
  await page.getByRole("region", { name: "Smart albums" }).waitFor();
  const sections = await page.locator(".left h2").allTextContents();
  assert.deepEqual(sections.slice(0, 3), ["Smart albums", "Albums", "Dates"]);
  assert.deepEqual(await words(page, "Albums"), ["Trips", "The best 1"]);
  await page.waitForFunction(() => qfoto.gallery.albums.counts.size === 3);
  assert.deepEqual(await words(page, "Smart albums"), ["Ana by the river 1", "Broken ?", "Trips"]);
  await page.getByRole("region", { name: "Smart albums" }).getByRole("button", { name: "Trips" }).click();
  const portugal = await page.evaluate(() => qfoto.gallery.search.find(qfoto.query.parse("place:Portugal")).length);
  assert.ok(portugal > 0);
  assert.deepEqual(await words(page, "Smart albums"), ["Ana by the river 1", "Broken ?", "Trips", `Portugal ${portugal}`]);
  assert.deepEqual(await words(page, "Albums"), ["Trips", "The best 1"]); // folded by itself
  await page.reload();
  await page.getByRole("link", { name: /^Portugal/ }).first().waitFor(); // it is still open
  assert.deepEqual(page.complaints, []);
});

test("a smart album shows what its query finds, and an album its photos", async () => {
  const page = await made.open();
  await page.getByRole("link", { name: "Ana by the river" }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === 'person:"Ana Silva" river');
  assert.equal(await page.evaluate(() => qfoto.gallery.grid.rows.length), 1);
  const drawn = () => page.waitForFunction(() => qfoto.gallery.panel.parts === qfoto.gallery.parts);
  await drawn();
  assert.equal(await page.getByRole("link", { name: "Ana by the river" }).getAttribute("aria-current"), "true");
  await page.getByRole("link", { name: "The best" }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === 'album:"The best"');
  await drawn();
  assert.equal(await page.getByRole("link", { name: "Ana by the river" }).getAttribute("aria-current"), null);
  assert.equal(await page.getByRole("link", { name: "The best" }).getAttribute("aria-current"), "true");
  // With ⌘ or Ctrl the smart album is added to the query, all of it.
  await page.getByRole("link", { name: "Ana by the river" }).click({ modifiers: ["ControlOrMeta"] });
  await page.waitForFunction(() => qfoto.gallery.parts.length === 3);
  assert.equal(await page.evaluate(() => qfoto.gallery.grid.rows.length), 1);
  // One that cannot be read leads nowhere, and says why.
  const broken = page.locator(".entry", { hasText: "Broken" });
  assert.equal(await broken.getAttribute("href"), null);
  assert.match(await broken.getAttribute("title"), /cannot be read: date:never/);
  assert.deepEqual(page.complaints, []);
});

test("the panel on the right names a photo's albums", async () => {
  const page = await made.open('#q=album:"The best"', { viewport: { width: 1400, height: 900 } });
  await page.keyboard.press("Home");
  const right = page.getByRole("complementary", { name: "About the photo" });
  await right.getByRole("link", { name: "Lisbon 2023" }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === 'album:"Lisbon 2023"');
  assert.deepEqual(page.complaints, []);
});

test("counts are remembered until the library changes", async () => {
  const page = await made.open();
  await page.waitForFunction(() => qfoto.gallery.albums.counts.size === 3 && localStorage.length);
  await page.waitForFunction(() => qfoto.remember("counts")?.counts.length === 3);
  await page.addInitScript(() => {
    const idle = window.requestIdleCallback.bind(window);
    window.requestIdleCallback = (work, options) => options && idle(work, options); // nothing is counted now
  });
  await page.reload();
  await page.locator(".entry", { hasText: "Ana by the river" }).waitFor();
  assert.deepEqual((await words(page, "Smart albums"))[0], "Ana by the river 1");
  await page.evaluate(() => {
    qfoto.remember("counts", { ...qfoto.remember("counts"), mark: "another" });
  });
  await page.reload();
  await page.locator(".entry", { hasText: "Ana by the river" }).waitFor();
  assert.deepEqual((await words(page, "Smart albums"))[0], "Ana by the river");
});
