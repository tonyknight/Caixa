// The marks of the map, and the map's own files as the page reads them.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { load, python, QFOTO, storeOf } from "./load.mjs";

const qfoto = load("core", "query", "store", "search", "marks", "chart");
const { Marks } = qfoto;
const WORLD = { left: 0, top: 0, right: 1, bottom: 1 };

function many(count, seed = 7) {
  const next = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  const photos = Array.from({ length: count }, (_, k) => (k % 5 === 4 ? {} : { at: k % 3 ? [38 + next() * 2, -9 + next() * 3] : [next() * 150 - 70, next() * 360 - 180] }));
  const store = storeOf(photos);
  return { store, marks: new Marks(store, Uint32Array.from({ length: count }, (_, k) => k)) };
}

test("degrees become a place on the map, and come back", () => {
  assert.deepEqual([Marks.across(0), Marks.down(0), Marks.across(-180), Marks.across(180)], [0.5, 0.5, 0, 1]);
  for (const latitude of [-80, -33.45, 0, 38.7223, 84]) assert.ok(Math.abs(Marks.latitude(Marks.down(latitude)) - latitude) < 1e-9);
  assert.ok(Marks.down(90) >= 0 && Marks.down(-90) <= 1);
});

test("every photo with a position is in one mark, whatever the zoom", () => {
  const { marks } = many(3000);
  assert.equal(marks.rows.length, 2400);
  let before = 0;
  for (let zoom = 0; zoom <= 12; zoom++) {
    const found = marks.at(zoom, WORLD);
    assert.equal(found.reduce((sum, mark) => sum + mark.n, 0), 2400);
    assert.ok(found.length >= before, "marks open as the map comes closer");
    before = found.length;
    if (zoom > 7) continue;
    for (const [k, a] of found.entries()) {
      for (const b of found.slice(k + 1)) {
        const apart = [a.x - b.x, a.y - b.y].map((by) => Math.abs(by) * 256 * 2 ** zoom);
        assert.ok(Math.max(...apart) >= 49, `two marks over each other at zoom ${zoom}: ${apart}`);
      }
    }
  }
  assert.ok(before > 1500);
});

test("a mark's area finds its photos and no others", () => {
  const { store, marks } = many(2000, 11);
  const search = new qfoto.Search(store);
  for (const zoom of [1, 4, 8, 11]) {
    for (const { n, area, row } of marks.at(zoom, WORLD)) {
      const text = qfoto.query.writePart({ field: "area", values: area.map(String), not: false, exact: [false, false, false, false] });
      const found = search.find(qfoto.query.parse(text));
      assert.equal(found.length, n, text);
      assert.ok(found.includes(row));
    }
  }
});

test("only the marks of a part of the map are worked out, and they are the same", () => {
  const { marks } = many(3000);
  const all = new Map(marks.at(5, WORLD).map((mark) => [mark.key, mark.n]));
  const parts = [{ left: 0.45, right: 0.5, top: 0.35, bottom: 0.42 }, { left: 0.9, right: 1.1, top: 0.2, bottom: 0.7 }, { left: -0.1, right: 0.1, top: 0.2, bottom: 0.7 }];
  for (const part of parts) {
    const some = marks.at(5, part);
    assert.ok(some.length > 0);
    for (const { key, n } of some) assert.equal(n, all.get(key));
    assert.ok(some.reduce((sum, { n }) => sum + n, 0) >= marks.within(part));
  }
  assert.equal(marks.within(WORLD), 2400);
  assert.equal(marks.within(parts[1]), marks.within(parts[2]));
});

test("the photos fill the map the shorter way round", () => {
  const store = storeOf([{ at: [-17, 178] }, { at: [-18, -179] }, {}]);
  const { left, right } = new Marks(store, Uint32Array.of(0, 1, 2)).bounds();
  assert.ok(right - left < 0.01 && right > 1);
  assert.equal(new Marks(store, Uint32Array.of(2)).bounds(), null);
});

test("the page reads the map as it was packed", () => {
  const [lines, text] = JSON.parse(python("-c", `
import json, random
from qfoto import world
chance = random.Random(1)
lines = [[(chance.randrange(-300, 9000), chance.randrange(-300, 9000)) for _ in range(n)] for n in (4, 70, 2)]
print(json.dumps([lines, world.packed(lines)]))`));
  assert.deepEqual(qfoto.Chart.unpack(text), lines.map((line) => line.flat()));
  const file = readFileSync(join(QFOTO, "src/qfoto/gallery/world/world.js"), "utf8");
  const world = JSON.parse(file.slice('qfoto.world("world",'.length, -3));
  // Lisbon is on land, the middle of the Atlantic is not: by the sides crossed on the way out.
  const land = qfoto.Chart.unpack(world.land);
  const inside = (latitude, longitude) => {
    const [x, y] = [Marks.across(longitude) * 16384, Marks.down(latitude) * 16384];
    let odd = false;
    for (const ring of land) {
      for (let k = 0, j = ring.length - 2; k < ring.length; j = k, k += 2) {
        if (ring[k + 1] > y !== ring[j + 1] > y && x < ((ring[j] - ring[k]) * (y - ring[k + 1])) / (ring[j + 1] - ring[k + 1]) + ring[k]) odd = !odd;
      }
    }
    return odd;
  };
  assert.deepEqual([[39.5, -8], [47, 2], [-25, 135], [40, -100], [35, -40], [0, -150], [42, 50.5]].map((at) => inside(...at)), [true, true, true, true, false, false, false]);
});
