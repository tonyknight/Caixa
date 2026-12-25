// Street maps of where the photos were taken, in a browser.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { dirname } from "node:path";
import { python } from "../gallery/load.mjs";
import { library } from "./open.mjs";

let made;
before(async () => {
  made = await library({ family: true });
  assert.ok(Number(python("tests/street_library.py", made.root, dirname(made.root))) > 10);
});
afterEach(() => made.tidy());
after(() => made?.close());

const WIDE = { viewport: { width: 1300, height: 800 } };
const drawn = (page) => page.waitForFunction(() => {
  const { map } = qfoto.gallery;
  const now = JSON.stringify(map.at);
  const still = window.before === now; // (the names are written when the map rests)
  window.before = now;
  return still && !map.frame && map.whole === Math.floor(map.at.zoom) && map.drawn?.zoom === map.at.zoom && map.chart.done && map.chart.world.names && !map.goal;
}, null, { polling: 200 });
/** Look at the middle of a square of the map in which there are streets, and say what colours its parts have. */
const look = async (page, zoom) => {
  await page.evaluate((zoom) => {
    const { map } = qfoto.gallery;
    const [x, y] = [...map.chart.world.squares[14]][0].split("-").map(Number);
    map.look({ x: (x + 0.5) / 2 ** 14, y: (y + 0.5) / 2 ** 14, zoom });
  }, zoom);
  await drawn(page);
  return page.evaluate(() => {
    const { chart, at } = qfoto.gallery.map;
    const { canvas } = chart;
    const size = 256 * 2 ** (at.zoom - 14) * chart.dense; // of a square on the screen
    const pixel = document.createElement("canvas").getContext("2d");
    /** The colour at a place of the square, 4096 units across. */
    const colour = (right, below) => {
      const [x, y] = [canvas.width / 2 + (right / 4096 - 0.5) * size, canvas.height / 2 + (below / 4096 - 0.5) * size];
      return [...canvas.getContext("2d").getImageData(Math.round(x), Math.round(y), 1, 1).data].slice(0, 3).join();
    };
    const known = (name) => {
      pixel.fillStyle = chart.colours[name];
      pixel.fillRect(0, 0, 1, 1);
      return [...pixel.getImageData(0, 0, 1, 1).data].slice(0, 3).join();
    };
    return {
      there: { park: colour(1000, 1100), river: colour(3300, 1300), house: colour(2250, 450), avenue: colour(2700, 2048), lane: colour(1800, 700), land: colour(2700, 1300) },
      known: Object.fromEntries(["green", "sea", "building", "avenue", "street", "land"].map((name) => [name, known(name)])),
      turned: chart.named.filter(([, , , turn]) => turn !== undefined).map(([, , , turn]) => turn),
    };
  });
};
const right = ({ there, known }) => assert.deepEqual(there, { park: known.green, river: known.sea, house: known.building, avenue: known.avenue, lane: known.street, land: known.land });

for (const colorScheme of ["light", "dark"]) {
  test(`streets, houses, parks and water are drawn close by, with the names along the streets (${colorScheme})`, async () => {
    const page = await made.open("#view=map", { ...WIDE, colorScheme });
    await drawn(page);
    const near = await look(page, 15.5);
    right(near);
    assert.deepEqual([...new Set(near.turned)].sort(), [0, 90]);
    const { there, known } = await look(page, 17);
    assert.equal(there.avenue, known.avenue);
    assert.equal(await page.evaluate(() => qfoto.gallery.map.chart.closest), 17);
    const credit = page.getByRole("link", { name: "OpenStreetMap contributors" });
    assert.equal(await credit.getAttribute("href"), "https://www.openstreetmap.org/copyright");
    assert.deepEqual(page.complaints, []);
  });
}

test("served, they are there too", async () => {
  const at = await made.serve();
  const page = await made.open("#view=map", { ...WIDE, at });
  await drawn(page);
  right(await look(page, 15));
  assert.deepEqual(page.complaints, []);
});

test("a photo's own small map shows its streets, and leads to them", async () => {
  const page = await made.open("", WIDE);
  await page.evaluate(() => {
    const { grid, store } = qfoto.gallery;
    grid.take(grid.rows.findIndex((row) => !Number.isNaN(store.latitude[row])));
  });
  await page.waitForFunction(() => qfoto.gallery.info.small.chart?.done && qfoto.gallery.info.small.at.zoom === 15);
  await page.getByRole("button", { name: "Show it on the map" }).click();
  await drawn(page);
  assert.deepEqual(page.complaints, []);
});
