// One photo at a time, in a browser, with photos that were taken in.
import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { library } from "./open.mjs";

let made;
before(async () => (made = await library({ family: true })));
afterEach(() => made.tidy());
after(() => made?.close());

const now = (page) => page.evaluate(() => {
  const { detail, state, grid, store } = qfoto.gallery;
  return { shown: detail.shown, place: detail.place, row: detail.row, mark: state.photo, chosen: grid.chosen, own: detail.row >= 0 && store.mark(detail.row) };
});
const at = (page, place) => page.waitForFunction((place) => qfoto.gallery.detail.place === place, place);
/** The photo's own file is on the screen, not its thumbnail. */
const whole = (page) => page.waitForFunction(() => {
  const shows = document.querySelector(".stage img");
  return shows && !shows.src.includes(".qfoto") && shows.complete;
});
const closed = (page) => page.waitForFunction(() => !qfoto.gallery.detail.shown);

test("two clicks open a photo: its large thumbnail at once, then the file itself, and its neighbours", async () => {
  const page = await made.open();
  await page.evaluate(() => {
    window.seen = [];
    new MutationObserver((all) => all.forEach(({ addedNodes }) => addedNodes.forEach((one) => window.seen.push(one.src)))).observe(document.querySelector(".stage"), { childList: true });
  });
  await page.getByRole("link", { name: /^Photo,/ }).nth(5).dblclick();
  await whole(page);
  const seen = await page.evaluate(() => window.seen);
  assert.equal(seen.length, 2);
  assert.match(seen[0], /\.qfoto\/thumbs\/large\//);
  const { store, row } = await page.evaluate(() => ({ store: qfoto.gallery.store.path(qfoto.gallery.detail.row), row: qfoto.gallery.detail.row }));
  assert.ok(decodeURIComponent(seen[1]).endsWith(store));
  assert.ok(row >= 0);
  await page.waitForFunction(() => {
    const { detail, store } = qfoto.gallery;
    return [detail.place - 1, detail.place + 1].every((place) => {
      const row = detail.rows[place];
      const file = store.video[row] ? detail.large(row) : detail.file(row);
      return detail.ready.get(file)?.complete;
    });
  });
  assert.ok((await page.evaluate(() => qfoto.gallery.detail.ready.size)) <= 8);
  assert.deepEqual(page.complaints, []);
});

test("every key does what it should", async () => {
  const page = await made.open();
  const last = await page.evaluate(() => qfoto.gallery.grid.rows.length - 1);
  await page.keyboard.press("ArrowDown"); // the first one: nothing was chosen
  await page.keyboard.press("ArrowRight");
  assert.equal((await now(page)).chosen, 1);
  const lines = await page.evaluate(() => [...qfoto.gallery.grid.layout.first]);
  await page.keyboard.press("ArrowDown");
  const below = (await now(page)).chosen;
  assert.ok(below >= lines[1] && below < lines[2]);
  await page.keyboard.press("ArrowUp");
  assert.ok((await now(page)).chosen < lines[1]);
  await page.keyboard.press("End");
  assert.equal((await now(page)).chosen, last);
  await page.keyboard.press("PageUp");
  assert.ok((await now(page)).chosen < last);
  await page.keyboard.press("Home");
  await page.keyboard.press("Enter");
  await at(page, 0);
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  await at(page, 2);
  await page.keyboard.press("ArrowLeft");
  await at(page, 1);
  await page.keyboard.press("End");
  await at(page, last);
  await page.keyboard.press("ArrowRight"); // there is none
  assert.equal((await now(page)).place, last);
  await page.keyboard.press("Home");
  await at(page, 0);
  await whole(page);
  const width = () => page.evaluate(() => document.querySelector(".stage img").getBoundingClientRect().width);
  const fits = await width();
  await page.keyboard.press("+");
  await page.keyboard.press("+");
  assert.ok(Math.abs((await width()) / fits - 2.25) < 0.01);
  await page.keyboard.press("-");
  assert.ok(Math.abs((await width()) / fits - 1.5) < 0.01);
  await page.keyboard.press("0");
  assert.equal(await width(), fits);
  const about = () => page.getByRole("complementary", { name: "About the photo" }).isVisible();
  const was = await about();
  await page.keyboard.press("i");
  assert.equal(await about(), !was);
  await page.keyboard.press("i");
  await page.keyboard.press("f");
  await page.waitForFunction(() => document.fullscreenElement === qfoto.gallery.detail.element);
  await page.keyboard.press("f");
  await page.waitForFunction(() => !document.fullscreenElement);
  await page.keyboard.press("Escape");
  await closed(page);
  assert.deepEqual(page.complaints, []);
});

test("Escape and going back return to the same place, with the photo last seen chosen", async () => {
  const page = await made.open("#q=date:2010..", { viewport: { width: 700, height: 420 } });
  await page.evaluate(() => qfoto.gallery.grid.scrollTo(900));
  const y = await page.evaluate(() => qfoto.gallery.grid.y);
  const start = await page.evaluate(() => qfoto.gallery.grid.middle());
  await page.evaluate((place) => qfoto.gallery.grid.take(place), start);
  await page.keyboard.press("Enter");
  await at(page, start);
  const direct = page.url();
  await page.keyboard.press("ArrowRight");
  await at(page, start + 1);
  await page.waitForFunction((direct) => location.href !== direct, direct);
  await page.keyboard.press("Escape");
  await closed(page);
  const after = await now(page);
  assert.equal(after.chosen, start + 1);
  assert.equal(after.mark, "");
  assert.ok(Math.abs((await page.evaluate(() => qfoto.gallery.grid.y)) - y) < 220); // the next photo may be one line below
  assert.match(page.url(), /#q=date:2010\.\.$/);
  await page.goForward();
  await at(page, start + 1);
  await page.goBack();
  await closed(page);
  assert.deepEqual(page.complaints, []);
});

test("a photo's link opens it, and leads to the gallery", async () => {
  const first = await made.open();
  const mark = await first.evaluate(() => qfoto.gallery.store.mark(qfoto.gallery.grid.rows[20]));
  const page = await made.open(`#photo=${mark}`);
  await at(page, 20);
  assert.equal((await now(page)).own, mark);
  await page.reload();
  await page.waitForFunction(() => window.qfoto?.gallery);
  await at(page, 20);
  await page.getByRole("button", { name: "Back to the gallery" }).click();
  await closed(page);
  assert.equal((await now(page)).chosen, 20);
  const none = await made.open("#photo=0123456789abcdef");
  await none.getByText(/is not in this library/).waitFor();
  await none.getByRole("button", { name: "Show the gallery" }).click();
  assert.equal(await none.getByText(/is not in this library/).count(), 0);
  // A photo that a query does not find is shown, by itself.
  const alone = await made.open(`#q=nothing+like+it&photo=${mark}`);
  await alone.waitForFunction(() => qfoto.gallery.detail.shown);
  assert.equal((await now(alone)).place, -1);
  assert.deepEqual([...page.complaints, ...none.complaints, ...alone.complaints], []);
});

test("a video plays with Space, and stops when it is left", async () => {
  const page = await made.open("#q=kind:video");
  await page.keyboard.press("Home");
  await page.keyboard.press("Enter");
  const video = page.locator(".stage video");
  await video.waitFor();
  await page.waitForFunction(() => document.querySelector(".stage video").readyState > 1);
  await page.keyboard.press(" ");
  await page.waitForFunction(() => document.querySelector(".stage video").currentTime > 0);
  await page.evaluate(() => (window.left = document.querySelector(".stage video")));
  await page.keyboard.press("Escape");
  await closed(page);
  assert.equal(await page.evaluate(() => window.left.paused), true);
  assert.deepEqual(page.complaints, []);
});

test("what the browser cannot show has its thumbnail and a link to the file", async () => {
  const page = await made.open();
  const paths = await page.evaluate(() => {
    const { store, grid } = qfoto.gallery;
    const first = (kind) => grid.rows.find((row) => store.video[row] === kind);
    return [0, 1].map((kind) => [grid.rows.indexOf(first(kind)), store.path(first(kind))]);
  });
  for (const [place, path] of paths) {
    writeFileSync(join(made.root, path), "not what it was");
    await page.evaluate((place) => qfoto.gallery.open(qfoto.gallery.grid.rows[place]), place);
    const note = page.locator(".note");
    await note.waitFor();
    assert.match(await note.textContent(), /cannot show this (JPG|MP4) file/);
    assert.ok(decodeURIComponent(await note.getByRole("link").getAttribute("href")).endsWith(path));
    assert.match(await page.locator(".stage img").getAttribute("src"), /thumbs\/large/);
  }
});

test("a large photo is moved with the pointer, and two clicks go to one to one and back", async () => {
  const page = await made.open();
  await page.getByRole("link", { name: /^Photo,/ }).nth(5).dblclick();
  await whole(page);
  const place = () => page.evaluate(() => { const box = document.querySelector(".stage img").getBoundingClientRect(); return [box.x, box.y, box.width].map(Math.round); });
  const fits = await place();
  await page.mouse.dblclick(500, 400);
  const large = await place();
  assert.ok(large[2] > fits[2] * 1.9);
  await page.mouse.move(500, 400);
  await page.mouse.down();
  await page.mouse.move(440, 370, { steps: 3 });
  await page.mouse.up();
  const moved = await place();
  assert.deepEqual([moved[0] - large[0], moved[1] - large[1]], [-60, -30]);
  await page.mouse.dblclick(500, 400);
  assert.deepEqual(await place(), fits);
  assert.deepEqual(page.complaints, []);
});

test("a box with the name is around each face, also when the photo is larger, and a button hides them", async () => {
  const page = await made.open();
  const open = async (what) => {
    const row = await page.evaluate((what) => {
      const { store } = qfoto.gallery;
      return Array.from(store.id.keys()).find((row) => store.path(row).includes(what));
    }, what);
    await page.evaluate((row) => qfoto.gallery.open(row), row);
    await page.waitForFunction((row) => qfoto.gallery.detail.row === row, row);
    await whole(page);
  };
  const button = page.getByRole("button", { name: /^Faces/ });
  const box = page.locator(".faces > *");
  const places = () => page.evaluate(() => {
    const photo = document.querySelector(".stage img").getBoundingClientRect();
    return [...document.querySelectorAll(".faces > *")].map((one) => {
      const { left, top, width, height } = one.getBoundingClientRect();
      return [(left - photo.left) / photo.width, (top - photo.top) / photo.height, width / photo.width, height / photo.height].map((n) => Math.round(n * 100) / 100);
    });
  });
  // One that is stored on its side: the face is where it is seen.
  await open("(2018-05-01) 10-00-06");
  await box.waitFor();
  assert.equal(await box.innerText(), "Ana Silva");
  assert.equal(await button.innerText(), "Faces (1)");
  assert.equal(await button.getAttribute("aria-pressed"), "true");
  const seen = [[0.2, 0.32, 0.2, 0.27]];
  assert.deepEqual(await places(), seen);
  await page.keyboard.press("+");
  await page.keyboard.press("+");
  await page.mouse.move(600, 400);
  await page.mouse.down(); // the box does not come between the pointer and the photo
  await page.mouse.move(560, 380);
  await page.mouse.up();
  assert.ok((await page.evaluate(() => qfoto.gallery.detail.at.x)) !== 0);
  assert.deepEqual(await places(), seen);
  await button.click();
  assert.equal(await box.isVisible(), false);
  await page.keyboard.press("b");
  assert.equal(await box.isVisible(), true);
  await page.keyboard.press("b");
  // The choice goes for the next photo, and the next visit.
  await open("(2018-05-01) 10-00-01");
  await button.waitFor();
  assert.equal(await box.isVisible(), false);
  await page.reload();
  await button.waitFor();
  assert.equal(await button.getAttribute("aria-pressed"), "false");
  assert.equal(await box.isVisible(), false);
  // Where there is no face there is no button.
  await open("Undated/drawing.webp");
  await page.waitForFunction(() => document.querySelectorAll(".faces > *").length === 0);
  assert.equal(await button.isVisible(), false);
  assert.deepEqual(page.complaints, []);
});

test("a Live Photo has a sign, and plays its clip in its place", async () => {
  const page = await made.open();
  const { rows, photos, mark } = await page.evaluate(() => {
    const { store, said } = qfoto.gallery;
    const rows = [...store.live].flatMap((is, row) => (is ? [row] : []));
    return { rows: rows.map((row) => [store.video[row], store.live[row]]), photos: [store.count, said.photos], mark: store.mark(rows[0]) };
  });
  assert.deepEqual(rows, [[0, 1]]); // (IMG_0007.JPG; IMG_0007.MOV is nowhere by itself)
  assert.equal(photos[0], photos[1]);
  await page.evaluate((mark) => qfoto.gallery.open(qfoto.gallery.store.find(mark)), mark);
  await whole(page);
  const button = page.getByRole("button", { name: "Play its clip" });
  const pressed = () => button.getAttribute("aria-pressed");
  assert.equal(await pressed(), "false");
  await button.click();
  await page.waitForFunction(() => document.querySelector(".stage video")?.currentTime > 0);
  assert.match(decodeURIComponent(await page.locator(".stage video").getAttribute("src")), /\.MOV$/);
  assert.equal(await pressed(), "true");
  await whole(page); // at its end the photo is there again
  assert.equal(await pressed(), "false");
  await page.keyboard.press("l");
  await page.waitForSelector(".stage video");
  await page.keyboard.press("l");
  await whole(page);
  await page.keyboard.press("l");
  await page.waitForSelector(".stage video");
  await page.keyboard.press("ArrowRight"); // another photo: nothing goes on behind it
  assert.equal(await page.evaluate(() => qfoto.gallery.detail.playing), null);
  assert.equal(await button.isVisible(), false);
  await page.keyboard.press("Escape");
  await closed(page);
  const signed = await page.evaluate(() => [...document.querySelectorAll(".photo.live")].map((one) => one.getAttribute("aria-label")));
  assert.equal(signed.length, 1);
  assert.match(signed[0], /^Photo, .*, with a clip$/);
  assert.deepEqual(page.complaints, []);
});
