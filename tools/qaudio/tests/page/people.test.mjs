// Who did what, and with whom.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qaudio = load("core", "query", "store", "search", "people");
const store = storeOf([
  { title: "One", artist: "Ana", album: "Quay", year: 1980, composer: ["José", "Ana"], credits: [["Rui", "performer", "trumpet"], ["Eva", "producer"]] },
  { title: "Two", artist: "Ana", guests: ["Zeno"], album: "Quay", year: 1980, credits: [["Rui", "performer", "trumpet"], ["Rui", "performer", "piano"]] },
  { title: "Three", artist: "Zeno", guests: ["Ana"], album: "Rain", year: 1984 },
  { title: "Four", artist: "Zeno", album: "Rain", year: 1984, credits: [["Ana", "conductor"], ["Zeno", "album_artist"]] },
]);
const name = (place) => store.names.name[place];
const titles = (rows) => rows.map((row) => store.title(row)).join(" ");

test("every part someone has, a role at a time", () => {
  const parts = (who) => qaudio.partsOf(store, store.named(who)).map(({ role, details, rows }) => [role, details.join(" "), titles(rows)].join("|"));
  assert.deepEqual(parts("Ana"), ["guest||Three", "composer||One", "conductor||Four"]);
  assert.deepEqual(parts("Rui"), ["performer|trumpet piano|One Two"]);
  assert.deepEqual(parts("Zeno"), ["guest||Two"]);
});

test("who did what on an album", () => {
  const parts = qaudio.partsIn(store, store.inAlbum.of(store.titled("Quay")));
  assert.deepEqual(parts.map(({ role, who }) => [role, who.map((one) => `${name(one.name)} ${one.rows.length}`).join(", ")]), [["guest", "Zeno 1"], ["composer", "José 1, Ana 1"], ["performer", "Rui 2"], ["producer", "Eva 1"]]);
});

test("who played with whom", () => {
  const with_ = (who) => qaudio.company(store, store.named(who)).map(({ place, count }) => `${name(place)} ${count}`);
  assert.deepEqual(with_("Ana"), ["Zeno 3", "Rui 2"]); // not the producer, nor who wrote it
  assert.deepEqual(with_("Rui"), ["Ana 2", "Zeno 1"]);
  assert.deepEqual(qaudio.alsoOn(store, store.named("Ana")).map((album) => store.albums.title[album]), ["Rain"]);
});

test("with: finds players and conductors too", () => {
  const search = new qaudio.Search(store);
  const find = (text) => titles([...search.find(qaudio.query.parse(text))]);
  assert.equal(find("with:rui"), "One Two");
  assert.equal(find("with:ana"), "One Two Three Four");
  assert.equal(find("artist:ana"), "One Two Three");
  search.forget();
  assert.equal(find("-with:eva with:ana"), "Two Three Four");
});
