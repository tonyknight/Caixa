// Rows of photos: every photo once, in order, each line as wide as the page.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load } from "./load.mjs";

const qfoto = load("core", "layout");

test("lines fill the width and keep near the height asked for", () => {
  const shape = Float32Array.from({ length: 5000 }, (_, k) => [1.5, 0.667, 1.333, 0.75, 1.778, 1, 5, 0.1][k % 8]);
  const rows = Uint32Array.from({ length: 5000 }, (_, k) => k);
  const layout = qfoto.layout(rows, shape, 1200, 200, 4);
  assert.equal(layout.first[0], 0);
  assert.equal(layout.first[layout.lines], 5000);
  for (let line = 0; line < layout.lines; line++) {
    const of = rows.slice(layout.first[line], layout.first[line + 1]);
    assert.ok(of.length > 0);
    const wide = of.reduce((sum, row) => sum + qfoto.proportion(shape[row]) * layout.high[line], 0) + 4 * (of.length - 1);
    if (line < layout.lines - 1) assert.ok(Math.abs(wide - 1200) < 0.5, `${wide}`);
    assert.ok(layout.high[line] < 290 && layout.high[line] > 130, `${layout.high[line]}`);
    assert.ok(Math.abs(layout.top[line + 1] - layout.top[line] - layout.high[line] - 4) < 1e-3);
  }
  for (const y of [0, 1, 999, 5000.5, layout.total - 1]) {
    const line = qfoto.lineAt(layout, y);
    assert.ok(layout.top[line] <= y && y < layout.top[line + 1]);
  }
  for (const place of [0, 1, 777, 4999]) {
    const line = qfoto.lineOf(layout, place);
    assert.ok(layout.first[line] <= place && place < layout.first[line + 1]);
  }
});

test("no photos, and one", () => {
  const shape = Float32Array.from([1.5]);
  assert.equal(qfoto.layout(new Uint32Array(0), shape, 1200, 200, 4).lines, 0);
  const one = qfoto.layout(Uint32Array.from([0]), shape, 1200, 200, 4);
  assert.deepEqual([one.lines, one.high[0], one.total], [1, 200, 200]);
});
