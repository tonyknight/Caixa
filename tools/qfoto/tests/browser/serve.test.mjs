// The gallery served by `qfoto serve`: the same, and albums can be made and changed.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { library } from "./open.mjs";

let made;
let at;
before(async () => {
  made = await library({ family: true });
  at = await made.serve();
});
afterEach(() => made.tidy());
after(() => made?.close());

const WIDE = { viewport: { width: 1400, height: 850 } };
const picked = (page) => page.evaluate(() => {
  const { grid } = qfoto.gallery;
  return [...grid.picked].map((row) => grid.rows.indexOf(row)).sort((a, b) => a - b);
});
const drawn = (page) => page.evaluate(() => [...qfoto.gallery.grid.drawn].filter(([, photo]) => photo.classList.contains("picked")).map(([place]) => place).sort((a, b) => a - b));
const photo = async (page, place) => {
  const { x, y } = await page.evaluate((place) => {
    const { x, y } = qfoto.gallery.grid.drawn.get(place).getBoundingClientRect();
    return { x, y };
  }, place);
  return [x + 25, y + 40];
};

test("the same gallery, by its own scripts only", async () => {
  const page = await made.open("", { at, ...WIDE });
  const from = await made.open("", WIDE);
  const words = (page) => page.evaluate(() => [qfoto.gallery.grid.rows.length, document.title, ...[...document.querySelectorAll(".bar .button, .left .entry")].map((one) => one.innerText)]);
  assert.deepEqual(await words(page), await words(from));
  await page.waitForFunction(() => document.querySelectorAll(".photo.here").length > 5);
  // What is not one of its scripts does not run, wherever it comes from.
  const ran = await page.evaluate(async () => {
    const script = document.createElement("script");
    script.textContent = "window.ran = 1";
    document.head.append(script);
    const other = document.createElement("script");
    other.src = "2023/run.js";
    await new Promise((done) => ((other.onload = other.onerror = done), document.head.append(other)));
    return window.ran;
  });
  assert.equal(ran, undefined);
  assert.equal(page.complaints.length, 2, page.complaints.join("\n"));
  assert.ok(page.complaints.every((said) => /Content Security Policy/.test(said)));
  assert.deepEqual(from.complaints, []);
});

test("the map, the detail view and the full metadata work as from the folder", async () => {
  const page = await made.open("", { at, ...WIDE });
  await page.mouse.click(...(await photo(page, 0)));
  await page.getByText("Fingerprint", { exact: true }).or(page.getByRole("heading", { name: "Camera" })).first().waitFor();
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => qfoto.gallery.detail.pixels);
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Map", exact: true }).click();
  await page.waitForFunction(() => qfoto.gallery.map.chart.done && qfoto.gallery.map.buttons.size);
  assert.deepEqual(page.complaints, []);
});

test("a video can be moved through", async () => {
  const page = await made.open("#q=kind:video", { at });
  const parts = [];
  page.on("response", (answer) => /\.(mov|mp4|avi)$/i.test(answer.url()) && parts.push(answer.status()));
  await page.evaluate(() => qfoto.gallery.open(qfoto.gallery.grid.rows.find((row) => /mp4$/i.test(qfoto.gallery.store.name(row))) ?? qfoto.gallery.grid.rows[0]));
  await page.waitForFunction(() => qfoto.gallery.detail.playing?.readyState >= 2);
  const there = await page.evaluate(async () => {
    const { playing } = qfoto.gallery.detail;
    const to = playing.duration * 0.7;
    await new Promise((done) => ((playing.onseeked = done), (playing.currentTime = to)));
    return [playing.currentTime, to, playing.seekable.end(0) >= playing.duration - 0.01];
  });
  assert.ok(Math.abs(there[0] - there[1]) < 0.2 && there[2]);
  assert.ok(parts.length && parts.every((status) => status === 206), String(parts));
  assert.deepEqual(page.complaints, []);
});

test("several photos are selected with the pointer", async () => {
  const page = await made.open("", { at, ...WIDE });
  const click = async (place, ...keys) => {
    for (const key of keys) await page.keyboard.down(key);
    await page.mouse.click(...(await photo(page, place)));
    for (const key of keys) await page.keyboard.up(key);
  };
  const bar = page.locator(".several");
  await click(1);
  assert.deepEqual(await picked(page), []);
  assert.equal(await bar.isVisible(), false);
  await click(3, "Control"); // the one chosen before is the first
  assert.deepEqual(await picked(page), [1, 3]);
  assert.deepEqual(await drawn(page), [1, 3]);
  assert.equal(await bar.getByRole("status").innerText(), "2 photos selected");
  assert.match(await page.locator(".photo.picked").first().getAttribute("aria-label"), /, selected$/);
  await click(1, "Meta");
  assert.deepEqual(await picked(page), [3]);
  assert.equal(await bar.getByRole("status").innerText(), "1 photo selected");
  await click(3); // a plain click chooses one, and it alone
  assert.deepEqual(await picked(page), []);
  await click(6, "Shift");
  assert.deepEqual(await picked(page), [3, 4, 5, 6]);
  await click(2, "Shift");
  assert.deepEqual(await picked(page), [2, 3]);
  await bar.getByRole("button", { name: "Clear" }).click();
  assert.deepEqual([await picked(page), await drawn(page), await bar.isVisible()], [[], [], false]);
  assert.equal(await page.evaluate(() => qfoto.gallery.detail.shown), false);
  assert.deepEqual(page.complaints, []);
});

test("and with the keys", async () => {
  const page = await made.open("", { at, ...WIDE });
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("x");
  assert.deepEqual(await picked(page), [0]);
  await page.keyboard.press("Shift+ArrowRight");
  await page.keyboard.press("Shift+ArrowRight");
  assert.deepEqual(await picked(page), [0, 1, 2]);
  await page.keyboard.press("Shift+ArrowLeft");
  assert.deepEqual(await picked(page), [0, 1]);
  await page.keyboard.press("Escape");
  assert.deepEqual(await picked(page), []);
  await page.keyboard.press("Shift+End");
  const n = await page.evaluate(() => qfoto.gallery.grid.rows.length);
  assert.equal((await picked(page)).length, n - 1); // from the second to the last
  await page.keyboard.press("Home");
  assert.deepEqual(await picked(page), []);
  await page.keyboard.press("Control+a");
  assert.equal((await picked(page)).length, n);
  // Another query has other photos: none of them is selected.
  await page.getByRole("link", { name: /^2023/ }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === "date:2023");
  assert.deepEqual(await picked(page), []);
  // In the search box the keys are for its words.
  await page.keyboard.press("/");
  await page.keyboard.type("xa");
  await page.keyboard.press("Control+a");
  assert.deepEqual(await picked(page), []);
  assert.deepEqual(page.complaints, []);
});

test("from the folder, and read-only, nothing of it is offered", async () => {
  const quiet = await made.serve("--read-only");
  for (const where of [undefined, quiet]) {
    const page = await made.open("", { at: where, ...WIDE });
    await page.mouse.click(...(await photo(page, 1)));
    await page.keyboard.press("x");
    await page.keyboard.press("Shift+ArrowRight");
    assert.deepEqual(await picked(page), []);
    assert.equal(await page.locator(".several").isVisible(), false);
    assert.deepEqual(page.complaints, []);
  }
});
