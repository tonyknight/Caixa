// Finding: what each kind of query gives.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qvideo = load("core", "query", "store", "search");
const music = storeOf([
  { title: "Night Ferry", artist: "The Paper Lanterns", date: 1976, genres: ["Folk"], length: 187, pictures: 11 },
  { title: "Salt", artist: "Paper Kites", guests: ["Ana Ferrão"], date: 1981, genres: ["Acid Jazz", "Funk"], length: 300, type: "mov", browser: 1, note: "Live" },
  { title: "Two Rivers", artist: "Ana Ferrão", genres: ["Jazz"], date: 19810405, length: 61, browser: 0 },
  { title: "Nocturne", artist: "Ærø Trio", date: 1990, added: 20040310 },
]);
const home = storeOf(
  [
    { title: "The boat", people: ["Ana Cruz", "Rui Prado"], subjects: "Lake House", date: 20040704, time: 66605 },
    { people: "Ana Cruz", tags: "Ana's Birthday", date: 20040810, caption: "On the ferry" },
    { tags: "Rui", date: 2005 },
    { title: "Tape" },
  ],
  { centre: "day" },
);
const finds = (store) => {
  const search = new qvideo.Search(store);
  return (text) => [...search.find(qvideo.query.parse(text))].map((row) => store.title(row)).sort().join("; ");
};
const [find, seek] = [finds(music), finds(home)];

test("a word, wherever it is", () => {
  assert.equal(find("ferry"), "Night Ferry");
  assert.equal(find("paper"), "Night Ferry; Salt");
  assert.equal(find("jazz"), "Salt; Two Rivers");
  assert.equal(find("live"), "Salt"); // a note
  assert.equal(find("ferrao"), "Salt; Two Rivers"); // without its accent
  assert.equal(find("erry"), ""); // from the start of a word only
  assert.equal(find('"fer"'), ""); // in quotes, to its end
  assert.equal(find('"paper lanterns"'), "Night Ferry");
  assert.equal(seek("ferry"), "Ana Cruz, Ana's Birthday"); // a caption
  assert.equal(seek("lake"), "The boat"); // a tag
});

test("titles are found where an artist has several of one year, which are sorted by them", () => {
  const some = finds(storeOf([{ title: "Salt", artist: "Ana", date: 1981 }, { title: "Night Ferry", artist: "Ana", date: 1981 }]));
  assert.equal(some("ferry"), "Night Ferry");
  assert.equal(some("title:salt"), "Salt");
});

test("all of the parts, not, and either", () => {
  assert.equal(find("paper -salt"), "Night Ferry");
  assert.equal(find("genre:folk,jazz"), "Night Ferry; Two Rivers");
  assert.equal(find("-year:1900..2000"), "");
  assert.equal(find("").split("; ").length, 4);
});

test("someone, by any spelling, else by their words", () => {
  assert.equal(find('artist:"paper lanterns, the"'), "Night Ferry");
  assert.equal(find('artist:"ana ferrao"'), "Salt; Two Rivers"); // theirs, or as a guest
  assert.equal(find("artist:paper"), "Night Ferry; Salt");
  assert.equal(find('artist:"aero trio"'), "Nocturne");
  assert.equal(seek('with:"ana cruz"'), "Ana Cruz, Ana's Birthday; The boat");
  assert.equal(seek("with:rui"), "Rui"); // one of this very name; it may be a person
  assert.equal(seek("with:lake"), ""); // (known to be none)
  assert.equal(seek("tag:lakehouse"), "The boat");
  assert.equal(seek("tag:ana -tag:rui"), "Ana Cruz, Ana's Birthday; The boat");
});

test("a genre is that genre; without such a one, those with the word", () => {
  assert.equal(find("genre:jazz"), "Two Rivers");
  assert.equal(find("genre:acid"), "Salt");
});

test("titles, years, days, lengths, kinds, and what is missing", () => {
  assert.equal(find("title:night"), "Night Ferry");
  assert.equal(find("year:1976..1981"), "Night Ferry; Salt; Two Rivers");
  assert.equal(find("date:1981-04"), "Two Rivers");
  assert.equal(seek("date:2004-07..2004-12"), "Ana Cruz, Ana's Birthday; The boat");
  assert.equal(find("added:2004"), "Nocturne");
  assert.equal(find("length:..3:00"), "Nocturne; Two Rivers");
  assert.equal(find("format:MOV"), "Salt");
  assert.equal(find("browser:no"), "Salt; Two Rivers");
  assert.equal(find("browser:yes"), "Night Ferry; Nocturne");
  assert.equal(find("missing:genre"), "Nocturne");
  assert.equal(find("missing:date"), "Night Ferry; Nocturne; Salt");
  assert.equal(find("missing:picture").split("; ").length, 3);
  assert.equal(seek("missing:year"), "Tape");
  assert.equal(seek("missing:tag"), "Tape");
  assert.equal(seek("missing:title"), "Ana Cruz, Ana's Birthday; Rui");
});

test("how often, when last, and stars", () => {
  const some = finds(storeOf([{ title: "a" }, { title: "b" }, { title: "c" }], {}, { plays: [0, 2, 7], last: [0, qvideo.dawn(20250105) + 5, qvideo.dawn(20240601)], stars: [0, 45, 30] }));
  assert.equal(some("plays:0"), "a");
  assert.equal(some("plays:3.."), "c");
  assert.equal(some("stars:4"), "b");
  assert.equal(some("played:2025"), "b");
  assert.equal(some("played:..2024"), "c");
});

test("what was found once is not looked for again", () => {
  const search = new qvideo.Search(music);
  const first = search.part(qvideo.query.parse("ferry")[0]);
  assert.equal(search.part(qvideo.query.parse("-ferry")[0]), first);
  for (let k = 0; k < 60; k++) search.part(qvideo.query.parse(`word${k}`)[0]);
  assert.ok(search.kept.size <= 48);
});
