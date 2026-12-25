// The store: pieces joined, photos in order, names and lasting links.
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, test } from "node:test";
import { HERE, load, pieces, python, storeOf } from "./load.mjs";

const qfoto = load("core", "store");
const folder = mkdtempSync(join(tmpdir(), "qfoto-"));
after(() => rmSync(folder, { recursive: true, force: true }));

test("text is searched the same way here as in qfoto itself", () => {
  for (const [text, expected] of JSON.parse(readFileSync(join(HERE, "../photos/words.json"), "utf8"))) {
    assert.equal(qfoto.words(text), expected);
  }
});

test("the pieces join into what the database holds", () => {
  python("tests/big_library.py", join(folder, "a"), "--photos", "5200", "--pictures", "0");
  const { manifest, pieces: all } = pieces(join(folder, "a"));
  assert.equal(all.length, 2);
  const store = new qfoto.Store(manifest.photos);
  for (const piece of all) store.add(piece);
  store.finish();
  const rows = JSON.parse(
    python("-c", `
import json, sqlite3, sys
run = sqlite3.connect(sys.argv[1]).execute
many = lambda sql: [[p for (p,) in run(sql, (i,))] for (i,) in run("SELECT photo_id FROM cx_photo ORDER BY photo_id").fetchall()]
print(json.dumps([
  run("SELECT photo_id, file_path, substr(original_sha256, 1, 16), cx_city, cx_camera_model, cx_event, media_kind = 'video', cx_latitude FROM cx_photo ORDER BY photo_id").fetchall(),
  many("SELECT DISTINCT person_name FROM cx_photo_person JOIN cx_person USING (person_id) WHERE photo_id = ? ORDER BY 1"),
  [p for (p,) in run("SELECT photo_id FROM cx_photo ORDER BY cx_date_taken DESC NULLS LAST, photo_id")],
]))`, join(folder, "a/.qfoto/data/qfoto.db")),
  );
  rows[0].forEach(([id, path, mark, city, model, event, video, latitude], row) => {
    assert.equal(store.id[row], id);
    assert.equal(store.path(row), path);
    assert.equal(store.mark(row), mark);
    assert.equal(store.find(mark), row);
    assert.equal(store.place[row] < 0 ? null : store.places.list[store.place[row]][2], city);
    assert.equal(store.cameras.list[store.camera[row]][1], model);
    assert.equal(store.event[row] < 0 ? null : store.events.list[store.event[row]], event);
    assert.equal(store.video[row], video);
    if (latitude === null) assert.ok(Number.isNaN(store.latitude[row]));
    else assert.ok(Math.abs(store.latitude[row] - latitude) < 1e-4);
    assert.deepEqual([...store.who.of(row)].map((n) => store.people.list[n]).sort(), rows[1][row]);
  });
  const dates = [...store.byDate].map((row) => store.date[row]);
  assert.deepEqual(dates, dates.toSorted((a, b) => b - a));
  assert.equal(new Set(store.byDate).size, 5200);
  // Within one second by name, and photos of one name (in different folders) by their row.
  const { names, date } = store;
  const one = (a, b) => date[b] - date[a] || (names[a] < names[b] ? 1 : names[a] > names[b] ? -1 : b - a);
  assert.deepEqual([...store.byDate], [...store.byDate.keys()].sort(one));
  assert.ok(dates.some((date, k) => date === dates[k + 1]), "some have the same date");
});

test("a lasting link finds the photo that came first, and only a whole one", () => {
  const store = storeOf([{ id: 9, mark: "aaaa000000000001" }, { id: 4, mark: "aaaa000000000001" }, { id: 5, mark: "0000000000000001" }]);
  assert.equal(store.find("aaaa000000000001"), 1);
  assert.equal(store.find("AAAA000000000001ffffffffffffffff"), 1);
  assert.equal(store.find("aaaa"), -1);
  assert.equal(store.find("a000000000000100"), -1); // there only across two photos
});

test("a thumbnail has its photo's name, or another when that was too long", () => {
  const store = storeOf([{ name: "a.jpg", folder: "2020" }, { name: "b.jpg", folder: "2020", long: "2020/b~2.jpg" }]);
  assert.equal(store.thumbnail(0), "2020/a.jpg.jpg");
  assert.equal(store.thumbnail(1), "2020/b~2.jpg");
});
