// What the page knows of a vault: the order of everything, and what belongs together.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { load, python, reader, storeOf } from "./load.mjs";

const qvideo = load("core", "store");
const titles = (store, rows = store.order) => Array.from(rows, (row) => store.title(row));

test("entertainment: by artist, then by year, then by title", () => {
  const store = storeOf([
    { title: "Salt", artist: "The Paper Lanterns", date: 1983 },
    { title: "Undated", artist: "The Paper Lanterns" },
    { title: "Low Tide", artist: "Marta Quill", date: 1978, guests: "Rui Prado" },
    { title: "Night Ferry", artist: "The Paper Lanterns", date: 1981 },
    { title: "Amber", artist: "The Paper Lanterns", date: 1983 },
    { title: "Loose" },
  ]);
  assert.deepEqual(titles(store), ["Low Tide", "Night Ferry", "Amber", "Salt", "Undated", "Loose"]);
  assert.deepEqual(titles(store, store.byName.of(store.named("paper lanterns"))), ["Night Ferry", "Amber", "Salt", "Undated"]);
  assert.deepEqual(titles(store, store.byName.of(store.named("RUI PRADO"))), ["Low Tide"]);
  assert.deepEqual(Array.from(store.artists(), (one) => store.names.name[one]), ["Marta Quill", "The Paper Lanterns"]); // (who is only a guest is none)
  assert.equal(store.named("Nobody"), -1);
});

test("where a long video goes on is known until it was watched to its end", () => {
  const store = storeOf([{ title: "Tape", artist: "Ana", length: 4000 }]);
  store.stay(0, 1200, 77);
  assert.deepEqual([store.place[0], store.left[0], store.told.has("place")], [1200, 77, true]);
  store.stay(0, 0, 90);
  assert.deepEqual([store.place[0], store.left[0]], [0, 0]);
});

test("home videos: by day, then by time", () => {
  const store = storeOf(
    [
      { people: "Ana Cruz", date: 20040704, time: 66605 },
      { date: 20040704, time: 3600 },
      { title: "The boat", people: ["Rui Prado"], subjects: "Lake House", date: 20040704 },
      { title: "Tape" },
      { date: 1994, title: "Summer" },
      { tags: "Porto", date: 20040810, time: 0 },
    ],
    { centre: "day" },
  );
  assert.deepEqual(titles(store), ["Summer", "The boat", "4 July 2004, 01:00", "Ana Cruz", "Porto", "Tape"]);
  assert.deepEqual([store.days.date, store.days.start], [[19940000, 20040704, 20040810, 0], [0, 1, 4, 5, 6]]);
  assert.deepEqual(titles(store, store.between(20040700, 20040799)), ["The boat", "4 July 2004, 01:00", "Ana Cruz"]);
  assert.deepEqual(titles(store, store.between(20040000, 20049999)).length, 4);
  assert.deepEqual(titles(store, store.between(19000000, 19009999)), []);
  assert.deepEqual(titles(store, store.between(20050000, 20059999)), []);
  assert.deepEqual(titles(store, store.withTag.of(store.tagNamed("lakehouse"))), ["The boat"]);
  const [boat] = store.withTag.of(store.tagNamed("Lake House"));
  assert.deepEqual([store.tagsOf(boat, qvideo.PERSON), store.tagsOf(boat, qvideo.SUBJECT)].map((some) => some.map((tag) => store.tags.name[tag])), [["Rui Prado"], ["Lake House"]]);
  assert.deepEqual(Array.from(store.tagsThatAre(qvideo.PERSON), (tag) => store.tags.name[tag]), ["Ana Cruz", "Rui Prado"]);
});

test("one is found by its lasting name", () => {
  const store = storeOf([{ title: "a", mark: "00000000000000ab" }, { title: "b", mark: "ab00000000000000" }]);
  assert.equal(store.find("AB000000000000001234"), 1); // (not across the end of the first)
  assert.equal(store.find("ffffffffffffffff"), -1);
  assert.equal(store.find("nonsense"), -1);
  assert.deepEqual(store.findAll(["ab00000000000000", "ffffffffffffffff"]), [1, undefined]);
});

test("how loud it is played, and only turned down", () => {
  const store = storeOf([{ loud: -10, peak: -0.5 }, { loud: -30, peak: -20 }, {}]);
  assert.ok(Math.abs(store.gain(0) - 10 ** (-8 / 20)) < 0.001);
  assert.deepEqual([store.gain(1), store.gain(2)], [1, 1]);
  assert.equal(storeOf([{ loud: -10 }], { play: { even_volume: false } }).gain(0), 1); // (home videos are played as they are)
});

const BUILD = `
import sys
from pathlib import Path
sys.path.insert(0, "tests")
import large_video_vault
from qvideo import index
from qvideo.vault import Vault
for purpose in ("music", "home"):
    with Vault.open(large_video_vault.build(Path(sys.argv[1]), purpose, 400, 1)) as vault:
        index.VIDEOS = 150  # (several pieces)
        index.write(vault)
`;
let folder;
before(() => python("-c", BUILD, (folder = mkdtempSync(join(tmpdir(), "qvideo store ")))));
after(() => rmSync(folder, { recursive: true, force: true }));

/** The store of a vault, as the page reads it. */
function opened(name) {
  const read = reader(join(folder, "Video", name));
  const store = new qvideo.Store(read("manifest"));
  store.setNames(read("names"));
  store.setTags(read("tags"));
  for (const [number] of store.said.videos) store.add(read(`videos/${number}`));
  store.said.listening.forEach(([number], k) => store.addListening(k, read(`listening/${number}`)));
  return store.finish();
}

test("a vault in several pieces is one", () => {
  const music = opened("Music Videos");
  assert.deepEqual([music.count, music.said.videos.length], [400, 3]);
  for (const row of [0, 149, 150, 399]) {
    const [artist] = music.who(row, "artist");
    assert.ok(music.path(row).startsWith(`${music.names.name[artist]}/[${music.names.name[artist]}] [${music.own(row)}`), music.path(row));
    assert.equal(music.still(row), `.qvideo/stills/${music.mark(row)}-s.jpg`);
  }
  assert.equal(Array.from(music.artists()).reduce((all, one) => all + music.names.videos[one], 0), 400);
  assert.ok(music.told.has("plays"));
  const home = opened("Home Videos");
  const days = Array.from(home.order, (row) => home.date[row]).filter(Boolean);
  assert.deepEqual(days, [...days].sort((a, b) => a - b));
  for (const row of [3, 201]) assert.equal(home.path(row), `${home.folders.list[home.inFolder[row]]}/${home.file(row)}`);
  assert.equal(home.said.years.reduce((all, [, many]) => all + many, 0), 400);
});
