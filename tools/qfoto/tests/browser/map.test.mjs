// The map, in a browser, opened from the folder.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { library } from "./open.mjs";

let made;
before(async () => (made = await library({ photos: 3000 })));
afterEach(() => made.tidy());
after(() => made?.close());

const WIDE = { viewport: { width: 1300, height: 800 } };
const map = (page) => page.getByRole("region", { name: "Map", exact: true });
/** The map has been drawn, all of it, and stands still. */
const drawn = (page) => page.waitForFunction(() => {
  const { map } = qfoto.gallery;
  const now = JSON.stringify(map.at);
  const still = window.before === now;
  window.before = now;
  return still && !map.frame && map.whole === Math.floor(map.at.zoom) && map.drawn?.zoom === map.at.zoom && map.chart.done && map.chart.world.names && !map.goal;
}, null, { polling: 200 });
const onMap = async (page) => {
  await page.getByRole("button", { name: "Map", exact: true }).click();
  await map(page).waitFor();
  await drawn(page);
};
const positioned = (page) => page.evaluate(() => {
  const { store, grid } = qfoto.gallery;
  return [...grid.rows].filter((row) => !Number.isNaN(store.latitude[row])).length;
});
const total = (page) => page.evaluate(() => [...qfoto.gallery.map.buttons.values()].reduce((sum, { n }) => sum + n, 0));
const number = (n) => n.toLocaleString("en-US");

test("the map shows the photos of the query that have a position, and says how many have none", async () => {
  const page = await made.open("#q=kind:photo", WIDE);
  const asked = [];
  page.on("request", (request) => asked.push(request.url()));
  await onMap(page);
  assert.match(page.url(), /view=map/);
  const n = await positioned(page);
  const all = await page.evaluate(() => qfoto.gallery.grid.rows.length);
  assert.ok(n > 1000 && n < all);
  assert.equal(await total(page), n);
  assert.equal(await map(page).getByRole("status").innerText(), `${number(n)} photos, ${number(all - n)} without a position`);
  // Another query is on the map at once: the links of the panel lead to the map as well.
  await page.getByRole("link", { name: /^2019/ }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === "date:2019");
  await drawn(page);
  assert.equal(await total(page), await positioned(page));
  await map(page).getByRole("link", { name: /without a position/ }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === "date:2019 missing:position");
  assert.equal(await map(page).isVisible(), false);
  assert.ok(asked.length > 10 && asked.every((url) => url.startsWith("file:")), "nothing comes from the network");
  assert.deepEqual(page.complaints, []);
});

test("a click on a mark shows its photos, and going back leads to the same map", async () => {
  const page = await made.open("", WIDE);
  await onMap(page);
  await page.evaluate(() => qfoto.gallery.map.look({ x: 0.4745, y: 0.383, zoom: 6.3 }));
  await drawn(page);
  const at = await page.evaluate(() => qfoto.gallery.map.at);
  const [n, name] = await page.evaluate(() => {
    const { buttons, width, height } = qfoto.gallery.map;
    const middle = [...buttons.values()].filter(({ button, n }) => {
      const [x, y] = button.style.transform.match(/[\d.-]+/g).map(Number);
      return n > 1 && x > 100 && x < width - 150 && y > 60 && y < height - 120;
    });
    middle[0].button.id = "this";
    return [middle[0].n, middle[0].button.getAttribute("aria-label")];
  });
  assert.equal(name, `${number(n)} photos taken here`);
  await page.locator("#this").click();
  await page.waitForFunction(() => /^area:/.test(qfoto.gallery.state.q));
  assert.equal(await page.evaluate(() => qfoto.gallery.grid.rows.length), n);
  assert.equal(await map(page).isVisible(), false);
  assert.match(await page.locator(".tag").innerText(), /area/);
  await page.goBack();
  await map(page).waitFor();
  assert.deepEqual(await page.evaluate(() => qfoto.gallery.map.at), at);
  await page.goBack();
  await map(page).waitFor({ state: "hidden" });
  assert.deepEqual(page.complaints, []);
});

test("what the map shows can be shown as photos", async () => {
  const page = await made.open("", WIDE);
  await onMap(page);
  await page.evaluate(() => qfoto.gallery.map.look({ x: 0.476, y: 0.384, zoom: 7.1 }));
  await drawn(page);
  const button = map(page).getByRole("button", { name: /^Show these/ });
  await page.waitForFunction(() => qfoto.gallery.map.marks.within(qfoto.gallery.map.seen()) === Number(qfoto.gallery.map.these.textContent.replace(/\D/g, "")));
  const n = Number((await button.innerText()).replace(/\D/g, ""));
  assert.ok(n > 20 && n < 1000);
  await button.click();
  await page.waitForFunction(() => qfoto.gallery.state.view === "photos");
  const found = await page.evaluate(() => qfoto.gallery.grid.rows.length);
  assert.ok(Math.abs(found - n) <= 1, `${found} and ${n}`); // (an edge is rounded to ten metres)
  // From another part of the map, that area takes the place of the first.
  await onMap(page);
  await map(page).getByRole("button", { name: "Closer" }).click();
  await drawn(page);
  await map(page).getByRole("button", { name: /^Show th/ }).click();
  await page.waitForFunction(() => qfoto.gallery.state.view === "photos");
  assert.equal(await page.evaluate(() => qfoto.gallery.parts.length), 1);
  assert.deepEqual(page.complaints, []);
});

test("it is moved and brought closer with the pointer, the wheel, the keys and the buttons", async () => {
  const page = await made.open("#view=map", WIDE);
  await drawn(page);
  const at = () => page.evaluate(() => qfoto.gallery.map.at);
  const box = await map(page).boundingBox();
  await page.evaluate(() => qfoto.gallery.map.look({ x: 0.47, y: 0.38, zoom: 5 }));
  await drawn(page);
  let was = await at();
  // Dragging, also when it begins on a mark: the place under the pointer goes with it.
  const mark = await page.evaluate(() => [...qfoto.gallery.map.buttons.values()].map(({ button }) => button.getBoundingClientRect()).map(({ x, y }) => [x + 20, y + 20]).find(([x, y]) => x > 500 && x < 900 && y > 200 && y < 600));
  await page.mouse.move(...mark);
  await page.mouse.down();
  await page.mouse.move(mark[0] - 100, mark[1] + 50, { steps: 4 });
  await page.mouse.up();
  await drawn(page);
  let now = await at();
  const pixels = 256 * 2 ** 5;
  assert.ok(Math.abs((now.x - was.x) * pixels - 100) < 1 && Math.abs((now.y - was.y) * pixels + 50) < 1);
  assert.equal(await page.evaluate(() => qfoto.gallery.state.view), "map", "it was no click");
  // The wheel, at a place that stays where it is.
  const here = [box.x + 200, box.y + 150];
  const under = () => page.evaluate(([x, y]) => {
    const { at, width, height } = qfoto.gallery.map;
    const scale = 256 * 2 ** at.zoom;
    return [at.x + (x - width / 2) / scale, at.y + (y - height / 2) / scale];
  }, [200, 150]);
  const place = await under();
  await page.mouse.move(...here);
  await page.mouse.wheel(0, -200);
  await drawn(page);
  assert.ok((await at()).zoom > 5.5);
  assert.ok((await under()).every((part, k) => Math.abs(part - place[k]) * pixels < 1));
  // Two clicks, the buttons and the keys.
  was = await at();
  const empty = await page.evaluate(([left, top]) => {
    for (let y = top + 60; ; y += 15) for (let x = left + 40; x < left + 500; x += 15) if (document.elementFromPoint(x, y).closest(".marks, .chart") && !document.elementFromPoint(x, y).closest(".mark")) return [x, y];
  }, [box.x, box.y]);
  await page.mouse.dblclick(...empty);
  await drawn(page);
  assert.ok(Math.abs((await at()).zoom - was.zoom - 1) < 1e-9);
  await map(page).getByRole("button", { name: "Further away" }).click();
  await drawn(page);
  assert.ok(Math.abs((await at()).zoom - was.zoom) < 1e-9);
  await map(page).focus();
  await page.keyboard.press("+");
  await page.keyboard.press("+");
  await drawn(page);
  now = await at();
  assert.ok(Math.abs(now.zoom - was.zoom - 2) < 1e-9);
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowDown");
  await drawn(page);
  assert.ok((await at()).x > now.x && (await at()).y > now.y);
  await page.keyboard.press("0");
  await drawn(page);
  assert.ok((await at()).zoom < 4);
  for (let k = 0; k < 4; k++) await page.keyboard.press("-");
  await drawn(page);
  assert.ok((await at()).zoom >= Math.log2(box.width / 256) - 1e-9, "it always fills its place");
  await page.keyboard.press("Escape");
  await map(page).waitFor({ state: "hidden" });
  assert.deepEqual(page.complaints, []);
});

test("the window can change its size while the map moves", async () => {
  const page = await made.open("#view=map", WIDE);
  await drawn(page);
  await page.evaluate(async () => {
    const { map } = qfoto.gallery;
    for (let k = 0; k < 6; k++) {
      map.pan(60, 20, false);
      await new Promise(requestAnimationFrame);
      await new Promise(requestAnimationFrame);
      document.body.style.width = `${1200 - k * 60}px`; // the page is slow after it: the map rests before it is drawn
      await new Promise((done) => new ResizeObserver(done).observe(map.element));
      for (const from = performance.now(); performance.now() - from < 140; );
      await new Promise((done) => setTimeout(done));
    }
    document.body.style.width = "";
  });
  await drawn(page);
  assert.deepEqual(page.complaints, []);
});

test("two fingers bring it closer", async () => {
  const page = await made.open("#view=map", { ...WIDE, hasTouch: true });
  await drawn(page);
  await page.evaluate(() => qfoto.gallery.map.look({ x: 0.47, y: 0.38, zoom: 4 }));
  const touch = await page.context().newCDPSession(page);
  const send = (type, ...points) => touch.send("Input.dispatchTouchEvent", { type, touchPoints: points.map(([x, y], id) => ({ x, y, id })) });
  await send("touchStart", [600, 400], [700, 400]);
  for (let k = 1; k <= 10; k++) await send("touchMove", [600 - 10 * k, 400], [700 + 10 * k, 400]);
  await send("touchEnd");
  await drawn(page);
  const { x, zoom } = await page.evaluate(() => qfoto.gallery.map.at);
  assert.ok(Math.abs(zoom - 4 - Math.log2(3)) < 0.05, String(zoom));
  assert.ok(Math.abs(x - 0.47) < 0.02);
  assert.deepEqual(page.complaints, []);
});

test("land is land and sea is sea, by day and by night", async () => {
  const page = await made.open("#view=map", WIDE);
  await drawn(page);
  const colours = () => page.evaluate(() => {
    const { map } = qfoto.gallery;
    const { Marks } = qfoto;
    const look = (latitude, longitude) => {
      const scale = 256 * 2 ** map.at.zoom;
      const x = (Marks.across(longitude) - map.drawn.x) * scale + map.chart.canvas.clientWidth / 2;
      const y = (Marks.down(latitude) - map.drawn.y) * scale + map.chart.canvas.clientHeight / 2;
      const [r, g, b] = map.chart.canvas.getContext("2d").getImageData(Math.round(x * devicePixelRatio), Math.round(y * devicePixelRatio), 1, 1).data;
      return `#${[r, g, b].map((part) => part.toString(16).padStart(2, "0")).join("")}`;
    };
    const { land, sea } = map.chart.colours;
    return [look(39.3, -7.9) === land, look(38, -11) === sea, land];
  });
  for (const zoom of [3, 5, 8]) {
    await page.evaluate((zoom) => qfoto.gallery.map.look({ x: 0.4735, y: 0.383, zoom }), zoom);
    await drawn(page);
    assert.deepEqual((await colours()).slice(0, 2), [true, true], `at zoom ${zoom}`);
  }
  const [, , day] = await colours();
  await page.emulateMedia({ colorScheme: "dark" });
  await drawn(page);
  await page.waitForFunction((day) => qfoto.gallery.map.chart.colours && qfoto.gallery.map.chart.colours.land !== day && qfoto.gallery.map.chart.done, day);
  assert.deepEqual((await colours()).slice(0, 2), [true, true]);
  assert.deepEqual(page.complaints, []);
});

test("nothing on the map, and a photo's own small map", async () => {
  const page = await made.open("#q=missing:position&view=map", { viewport: { width: 1400, height: 900 } });
  await map(page).getByText("None of these photos has a position").waitFor();
  assert.equal(await map(page).getByRole("button", { name: /^Show/ }).count(), 0);
  await page.getByRole("link", { name: /^All photos/ }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === "" && qfoto.gallery.grid.rows.length > 1000);
  await page.keyboard.press("Escape");
  await map(page).waitFor({ state: "hidden" });
  const at = await page.evaluate(() => {
    const { grid, store } = qfoto.gallery;
    const place = grid.rows.findIndex((row) => store.latitude[row] > 30);
    grid.take(place);
    return [store.latitude[grid.rows[place]], store.longitude[grid.rows[place]]];
  });
  const small = page.getByRole("button", { name: "Show it on the map" });
  await small.waitFor();
  await page.waitForFunction(() => qfoto.gallery.info.small.chart?.done);
  await small.click();
  await map(page).waitFor();
  const there = await page.evaluate(() => [qfoto.Marks.latitude(qfoto.gallery.map.at.y), qfoto.Marks.longitude(qfoto.gallery.map.at.x)]);
  assert.ok(there.every((part, k) => Math.abs(part - at[k]) < 1e-6));
  assert.deepEqual(page.complaints, []);
});
