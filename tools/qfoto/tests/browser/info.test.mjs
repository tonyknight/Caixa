// The panel on the right, in a browser, with photos that were taken in.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { python } from "../gallery/load.mjs";
import { library } from "./open.mjs";

let made;
before(async () => (made = await library({ family: true })));
afterEach(() => made.tidy());
after(() => made?.close());

const WIDE = { viewport: { width: 1400, height: 900 } };
const choose = (page, caption) => page.evaluate((caption) => {
  const { grid, search } = qfoto.gallery;
  grid.take(grid.rows.indexOf(search.find(qfoto.query.parse(`"${caption}"`))[0]));
}, caption);

test("a click chooses a photo and shows what is known about it", async () => {
  const page = await made.open("", WIDE);
  const right = page.getByRole("complementary", { name: "About the photo" });
  assert.match(await right.textContent(), /Choose a photo/);
  await page.locator(".photo").nth(2).click();
  await right.getByText("When", { exact: true }).waitFor();
  assert.equal(await page.locator(".photo.chosen").count(), 1);
  assert.equal(await page.locator(".detail").isVisible(), false);
  await choose(page, "The family by the river");
  await right.getByText("The family by the river", { exact: true }).waitFor();
  for (const text of ["Tuesday 4 July 2023, 18:30:05", "UTC+1", "Family reunion", "Belém Tower", "38.7223° N, 9.1393° W", "13 m above the sea", "RF24-105mm F4 L IS USM"]) {
    assert.equal(await right.getByText(text, { exact: true }).count(), 1, text);
  }
  assert.deepEqual(page.complaints, []);
});

test("every value the database holds for a photo is shown", async () => {
  const page = await made.open("", WIDE);
  // What each column becomes is checked in `about.test.mjs`; here, that no column is forgotten.
  const columns = JSON.parse(python("-c", `
import json, sqlite3, sys
database = sqlite3.connect(sys.argv[1])
database.row_factory = sqlite3.Row
print(json.dumps([dict(row) for row in database.execute("SELECT * FROM cx_photo")]))
`, `${made.root}/.qfoto/data/qfoto.db`));
  const about = await page.evaluate(async () => {
    const { store, full } = qfoto.gallery;
    const said = {};
    for (let row = 0; row < store.count; row++) {
      const labels = qfoto.about(await full.of(row), (field, levels) => qfoto.query.nested(levels)).flatMap(({ lines }) => lines).map((line) => line.label);
      said[store.id[row]] = labels;
    }
    return said;
  });
  const LINE = { cx_width: "size", cx_height: "size", cx_orientation: "orientation", cx_date_taken: "date", cx_date_taken_precision: "date", cx_date_taken_utc_offset: "time zone",
    cx_caption: "caption", cx_headline: "headline", cx_event: "event", cx_source: "source", cx_camera_make: "camera", cx_camera_model: "camera", cx_camera_serial_number: "serial number",
    cx_lens_model: "lens", cx_software: "software", cx_aperture: "exposure", cx_exposure_seconds: "exposure", cx_iso: "exposure", cx_sublocation: "place", cx_city: "place",
    cx_state_province: "place", cx_country: "place", cx_country_code: "country code", cx_latitude: "position", cx_longitude: "position", cx_altitude_meters: "height",
    cx_gps_map_datum: "map datum", cx_gps_version: "GPS version", converted_from: "made from", original_sha256: "fingerprint", added_at: "added", file_modified_at: "changed", file_size_bytes: "size" };
  assert.ok(columns.length > 40);
  assert.equal(columns.filter((row) => row.clip_of).length, 1);
  for (const row of columns.filter((row) => !row.clip_of)) { // (a clip is a line of its photo)
    for (const [column, value] of Object.entries(row)) {
      if (value === null || /^cx_date_taken_(year|month|day|utc)$/.test(column) || !(column.startsWith("cx_") || LINE[column])) continue;
      assert.ok(LINE[column], `${column} has a line`);
      assert.ok(about[row.photo_id].includes(LINE[column]), `${column} of ${row.file_path}`);
    }
  }
});

test("a value leads to the photos that share it", async () => {
  const page = await made.open("", WIDE);
  const right = page.getByRole("complementary", { name: "About the photo" });
  await choose(page, "The family by the river");
  await right.getByRole("link", { name: "Ana Silva" }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === 'person:"Ana Silva"');
  assert.equal(await page.evaluate(() => qfoto.gallery.grid.rows.length), 13);
  await right.getByRole("link", { name: "Lisbon", exact: true }).last().click({ modifiers: ["ControlOrMeta"] });
  await page.waitForFunction(() => qfoto.gallery.parts.length === 2);
  // Every link of every photo finds that photo.
  const lost = await page.evaluate(async () => {
    const { store, info, search } = qfoto.gallery;
    const lost = [];
    for (let row = 0; row < store.count; row++) {
      await info.show(row);
      for (const link of info.element.querySelectorAll("a")) {
        if (link.narrows && !search.find(qfoto.query.parse(qfoto.query.write([link.narrows]))).includes(row)) lost.push([store.name(row), link.textContent]);
      }
    }
    return lost;
  });
  assert.deepEqual(lost, []);
  assert.deepEqual(page.complaints, []);
});

test("where sources disagreed, it says so and shows the others", async () => {
  const page = await made.open("", WIDE);
  const right = page.getByRole("complementary", { name: "About the photo" });
  await choose(page, "The family by the river");
  await right.getByText("Another source disagrees").first().click();
  const words = right.locator(".others").first();
  assert.match(await words.textContent(), /Shown: XMP Description.*IPTC Caption-Abstract/s);
});

test("the panel is hidden with a button or the letter I, and the gallery remembers", async () => {
  const page = await made.open("", WIDE);
  const right = page.getByRole("complementary", { name: "About the photo" });
  await page.getByRole("button", { name: "About the photo" }).click();
  assert.equal(await right.isVisible(), false);
  await choose(page, "The family by the river");
  await page.keyboard.press("i");
  await right.getByText("The family by the river", { exact: true }).waitFor(); // what was chosen meanwhile
  await page.keyboard.press("i");
  await page.reload();
  await page.waitForFunction(() => window.qfoto?.gallery);
  assert.equal(await right.isVisible(), false);
  assert.deepEqual(page.complaints, []);
});
