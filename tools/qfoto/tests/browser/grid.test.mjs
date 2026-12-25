// The bare gallery in a browser, opened from its folder.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { library } from "./open.mjs";

let made;
before(async () => (made = await library()));
afterEach(() => made.tidy());
after(() => made?.close());

const inPage = (page) => page.evaluate(() => qfoto.gallery.grid.drawn.size);
const settled = (page) => page.waitForFunction(() => { const all = [...qfoto.gallery.grid.drawn.values()]; return all.length && all.every((p) => p.classList.contains("here")); });

test("the newest photos are on the screen, at their own proportions", async () => {
  const page = await made.open();
  await settled(page);
  assert.match(await page.locator(".count").textContent(), /^3,000 photos$/);
  const photos = await page.evaluate(() => {
    const { store, grid } = qfoto.gallery;
    return [...grid.drawn.values()].sort((a, b) => a.place - b.place).map((p) => {
      const box = p.getBoundingClientRect();
      return { place: p.place, date: store.date[grid.rows[p.place]], off: Math.abs(box.width / box.height - p.image.naturalWidth / p.image.naturalHeight) };
    });
  });
  assert.equal(photos[0].place, 0);
  assert.ok(photos.every((p, k) => !k || p.date <= photos[k - 1].date));
  assert.ok(photos.filter((p) => p.off < 0.05).length > photos.length * 0.9); // (very wide ones are cut)
  assert.deepEqual(page.complaints, []);
});

test("wherever the page is scrolled, only what is near the screen is in it", async () => {
  const page = await made.open();
  for (const part of [0.1, 0.5, 0.93, 1, 0.3, 0]) {
    await page.evaluate((part) => {
      const s = document.querySelector(".grid");
      s.scrollTop = part * (s.scrollHeight - s.clientHeight);
    }, part);
    await page.waitForTimeout(200);
    await settled(page);
    assert.ok((await inPage(page)) < 130);
    // No empty place on the screen: every spot in the middle of it is a photo.
    const empty = await page.evaluate(() => {
      const box = document.querySelector(".grid").getBoundingClientRect();
      let missed = 0;
      for (let y = box.top + 60; y < box.bottom - 60; y += 53) for (let x = box.left + 40; x < box.right - 40; x += 97) {
        if (!document.elementFromPoint(x, y)?.closest(".photo")) missed++;
      }
      return missed;
    });
    // (the gaps between photos, and at the end a last line that may be short)
    assert.ok(empty <= (part === 1 ? 40 : 14), `${empty} empty at ${part}`);
  }
  assert.ok((await page.locator(".photo").count()) < 260); // with those kept to be used again
  assert.deepEqual(page.complaints, []);
});

test("more photos than a browser can make a page for are all reached, and move truly", async () => {
  const page = await made.open();
  const result = await page.evaluate(async () => {
    const { store, grid } = qfoto.gallery;
    const many = new Uint32Array(150000); // 150,000 large photos: many times what a page can hold
    for (let k = 0; k < many.length; k++) many[k] = k % store.count;
    grid.size(480);
    grid.show(many);
    const next = () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
    const seen = { total: grid.layout.total, tall: grid.tall };
    const s = grid.scroller;
    s.scrollTop = s.scrollHeight;
    await next();
    seen.last = Math.max(...grid.drawn.keys());
    s.scrollTop = s.scrollHeight / 2;
    await next();
    const y = grid.y;
    seen.half = y / grid.layout.total;
    for (let k = 0; k < 40; k++) (s.scrollTop += 100), await next();
    seen.moved = grid.y - y;
    s.scrollTop = 0;
    await next();
    seen.first = Math.min(...grid.drawn.keys());
    // Through the join near the end of the page, while there are more photos below.
    grid.scrollTo(grid.layout.total * 0.01);
    const before = grid.y;
    for (let k = 0; k < 30; k++) (s.scrollTop -= 50), await next();
    seen.back = before - grid.y;
    return seen;
  });
  assert.ok(result.total > 2e7 && result.tall <= 8e6);
  assert.equal(result.last, 149999);
  assert.ok(Math.abs(result.half - 0.5) < 0.01);
  assert.ok(Math.abs(result.moved - 4000) < 2, `${result.moved}`);
  assert.equal(result.first, 0);
  assert.ok(Math.abs(result.back - 1500) < 2, `${result.back}`);
});

test("the size slider keeps the place, and the size is remembered", async () => {
  const page = await made.open();
  await page.evaluate(() => qfoto.gallery.grid.scrollTo(20000));
  const middle = () => page.evaluate(() => { const g = qfoto.gallery.grid; return g.layout.first[qfoto.lineAt(g.layout, g.y + g.high / 2)]; });
  const was = await middle();
  await page.locator(".size input").fill("320");
  assert.ok(Math.abs((await middle()) - was) <= 6);
  await page.reload();
  await page.waitForFunction(() => window.qfoto?.gallery);
  assert.equal(await page.evaluate(() => qfoto.gallery.grid.height), 320);
});

test("until a photo is there its place is plain: no broken picture", async () => {
  const page = await made.open();
  await settled(page);
  const seen = await page.evaluate(() => {
    qfoto.gallery.grid.scrollTo(30000);
    return [...qfoto.gallery.grid.drawn.values()].map((p) => p.image).filter((i) => !i.naturalWidth && getComputedStyle(i).visibility !== "hidden").length;
  });
  assert.equal(seen, 0);
  await settled(page);
});

test("oldest first", async () => {
  const page = await made.open();
  await page.getByRole("button", { name: "Newest first" }).click();
  const dates = await page.evaluate(() => [...qfoto.gallery.grid.rows].map((r) => qfoto.gallery.store.date[r]));
  assert.ok(dates[0] <= dates.at(-1));
});

test("a large photo on the screen gets its large thumbnail", async () => {
  const page = await made.open();
  await page.locator(".size input").fill("400");
  await page.waitForFunction(() => [...document.querySelectorAll(".photo img")].some((i) => i.src.includes("/thumbs/large/") && i.naturalWidth > 500));
});

test("without scripts the page says what the folder is", async () => {
  const page = await made.open("", { javaScriptEnabled: false });
  assert.match(await page.locator("body").innerText(), /photo library of 3,000 photos and videos/);
});
