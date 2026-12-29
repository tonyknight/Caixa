// Playlists as the page has them: those of the vault, and those made or changed here.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { test } from "node:test";
import { load, PYTHON, QVIDEO, storeOf } from "./load.mjs";

const qvideo = load("core", "query", "store", "search", "values", "sort", "suggest", "lists");
const VIDEOS = [
  { title: "Salt", artist: "Ana Reis", date: 1978, genres: ["Folk"], length: 60 },
  { title: "Rope", artist: "Ana Reis", date: 1979, genres: ["Folk"] },
  { title: "Kite: a #1 song?", artist: ["Olle Brandt", "Ana Reis"], date: 1985, genres: ["Jazz"] },
];
const THERE = [
  { title: "Boat", file: "Playlists/Boat.json", note: "For Porto", creator: "Me", of: [2, -1, 1, 2], lost: [["Gone", "Nobody"]] },
  { title: "folk", file: "Playlists/x/folk.json", query: "genre:Folk", sort: "-title", of: [], lost: [] },
  { title: "Boat", file: "Playlists/Boat 2.json", of: [3], lost: [] },
];
function lists({ there = THERE, kept } = {}) {
  const store = storeOf(VIDEOS, { words: { centre: ["artist", "artists"], video: ["video", "videos"] } });
  let held = kept;
  const made = new qvideo.Lists(store, structuredClone(there), kept, (own) => (held = structuredClone(own)));
  made.search = new qvideo.Search(store);
  made.search.lists = made;
  return Object.assign(made, { held: () => held, titles: (list) => [...made.rows(list)].map((row) => store.title(row)) });
}

test("those of the vault, by name, with what is lost", () => {
  const made = lists();
  assert.deepEqual(made.all.map(({ title }) => title), ["Boat", "Boat (2)", "folk"]);
  assert.deepEqual(made.titles(made.named("boat")), ["Rope", "Salt", "Rope"]);
  assert.deepEqual(made.lost(made.named("Boat")), [{ title: "Gone", creator: "Nobody" }]);
  assert.deepEqual(made.titles(made.named("Folk")), ["Salt", "Rope"]); // it asks
});

test("playlist: finds what is on one; one that asks for itself does no harm", () => {
  const made = lists({ there: [...THERE, { title: "Round", file: "r", query: 'playlist:Round,folk', of: [], lost: [] }] });
  const find = (text) => [...made.search.find(qvideo.query.parse(text))].map((row) => made.store.title(row));
  assert.deepEqual(find("playlist:Boat genre:Jazz"), []);
  assert.deepEqual(find("playlist:boat"), ["Salt", "Rope"]);
  assert.deepEqual(find("playlist:bo"), ["Salt", "Rope", "Kite: a #1 song?"]); // both
  assert.deepEqual(find("playlist:round"), ["Salt", "Rope"]);
  assert.deepEqual(find("-playlist:folk"), ["Kite: a #1 song?"]);
});

test("one of the vault is changed in a copy, which stands for it until its file says the same", () => {
  const made = lists();
  const boat = () => made.named("Boat");
  made.move(boat(), 0, 1); // among the videos: Rope behind Salt, whatever is lost between them
  assert.deepEqual(made.titles(boat()), ["Salt", "Rope", "Rope"]);
  made.add(boat(), [2]);
  made.remove(boat(), [1]);
  assert.deepEqual(made.titles(boat()), ["Salt", "Rope", "Kite: a #1 song?"]);
  assert.equal(made.lost(boat()).length, 1);
  assert.equal(made.all.filter(({ title }) => title === "Boat").length, 1);
  assert.equal(made.beneath(boat()).title, "Boat");

  // the next time it is there again; and once the file is in the vault, the copy goes
  const again = lists({ kept: made.held() });
  assert.deepEqual(again.titles(again.named("Boat")), ["Salt", "Rope", "Kite: a #1 song?"]);
  const items = again.named("Boat").items;
  const lost = items.filter((one) => typeof one !== "number").map(({ title, creator }) => [title, creator]);
  let k = 0;
  const saved = { ...THERE[0], of: items.map((one) => (typeof one === "number" ? one + 1 : -++k)), lost };
  const after = lists({ there: [saved, ...THERE.slice(1)], kept: made.held() });
  assert.equal(after.named("Boat").own, undefined);
  assert.deepEqual(after.held(), []);

  made.drop(boat());
  assert.deepEqual(made.titles(boat()), ["Rope", "Salt", "Rope"]);
});

test("made here: a name that is free, another name, and gone", () => {
  const made = lists();
  const one = made.make("Boat", { rows: [0] });
  assert.equal(one.title, "Boat 2");
  assert.equal(made.describe(one, { title: "Night", note: "x" }).title, "Night");
  assert.deepEqual(made.held(), [{ title: "Night", note: "x", items: [made.store.mark(0)] }]);
  const asks = made.make("Old", { query: "year:..1980", sort: "title" });
  assert.deepEqual(made.titles(asks), ["Rope", "Salt"]);
  made.drop(asks);
  assert.equal(made.named("Old"), undefined);
});

test("a video that is not here now is kept", () => {
  const made = lists({ kept: [{ title: "Mine", note: "", items: ["f".repeat(16), "0".repeat(15) + "1"] }] });
  assert.deepEqual(made.titles(made.named("Mine")), ["Salt"]);
  made.add(made.named("Mine"), [1]);
  assert.deepEqual(made.held()[0].items, ["f".repeat(16), "0".repeat(15) + "1", "0".repeat(15) + "2"]);
  assert.match(made.file(made.named("Mine")).text, /"identifier":"qvideo:f{16}"/);
});

test("its file is one that qvideo reads", () => {
  const made = lists();
  const read = ({ text }) => {
    const code = "import sys, json; from qvideo import playlists; p = playlists.read(sys.stdin.buffer.read()); print(json.dumps([p.title, p.creator, p.note, p.query, p.sort, [[e.title, e.creator, e.length, e.location, e.film] for e in p.entries]]))";
    const ran = spawnSync(PYTHON, ["-c", code], { input: text, encoding: "utf8", cwd: QVIDEO });
    assert.equal(ran.status, 0, ran.stderr);
    return JSON.parse(ran.stdout);
  };
  made.add(made.named("Boat"), [2]);
  const file = made.file(made.named("Boat"));
  assert.equal(file.name, "Boat.json");
  assert.equal(file.text.split("\n").filter((line) => line.startsWith("    {")).length, 5);
  const [title, creator, note, query, , entries] = read(file);
  assert.deepEqual([title, creator, note, query], ["Boat", "Me", "For Porto", ""]);
  assert.deepEqual(entries[1], ["Gone", "Nobody", null, "", ""]);
  assert.deepEqual(entries[2], ["Salt", "Ana Reis", 60, "../0.mp4", "0".repeat(15) + "1"]);
  assert.equal(entries[4][1], "Olle Brandt, Ana Reis");
  const asks = made.make('What: "a/b"?', { query: 'genre:Folk with:"x y"', sort: "-year" });
  assert.equal(made.file(asks).name, "What - 'a-b'.json");
  assert.deepEqual(read(made.file(asks)), ['What: "a/b"?', "", "", 'genre:Folk with:"x y"', "-year", []]);
});

test("suggested by name", () => {
  const made = lists();
  const suggestions = new qvideo.Suggestions(made.search);
  assert.deepEqual(suggestions.for("boat", 4).filter((one) => one.kind === "playlist").map(({ list }) => list), ["Boat", "Boat (2)"]);
  assert.equal(suggestions.for("playlist:fo", 11)[0].insert, "folk ");
});

test("home videos are named by their files in it", () => {
  const store = storeOf([{ date: 20040704, people: "Ana Cruz", file: "(2004-07-04) 18-30-05 [Ana Cruz].mp4" }], { centre: "day" });
  const made = new qvideo.Lists(store, [], [], () => {});
  const [, track] = made.file(made.make("Summer", { rows: [0] })).text.split('"track": [\n');
  assert.equal(JSON.parse(track.split("\n")[0]).title, "(2004-07-04) 18-30-05 [Ana Cruz]");
  assert.equal(JSON.parse(track.split("\n")[0]).creator, undefined);
});
