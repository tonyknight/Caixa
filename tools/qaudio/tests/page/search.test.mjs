// Finding: what each kind of query gives.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qaudio = load("core", "query", "store", "search");
const store = storeOf([
  { title: "Night Ferry", artist: "The Paper Lanterns", album: "Tide Tables", year: 1976, genres: ["Folk"], length: 187, cover: "a" },
  { title: "Salt", artist: "Paper Kites", guests: ["Ana Ferrão"], album: "Night & Day", year: 1981, genres: ["Acid Jazz", "Funk"], length: 300, kind: "flac" },
  { title: "Two Rivers", artist: "Ana Ferrão", composer: "José Lume", genres: ["Jazz"], date: 19810405, length: 61 },
  { title: "Nocturne", artist: "Ærø Trio", album: "Tide Tables", of: "Ærø Trio", year: 1990, genres: [], added: 20040310 },
  { title: "The Last Boat", artist: [], show: "The Harbour Watch", station: "WQXD", host: "Rui Prado", date: 19420617 },
]);
const search = new qaudio.Search(store);
const find = (text) => [...search.find(qaudio.query.parse(text))].map((row) => store.title(row)).sort().join(", ");

test("a word, wherever it is", () => {
  assert.equal(find("ferry"), "Night Ferry");
  assert.equal(find("night"), "Night Ferry, Salt"); // a title and an album
  assert.equal(find("paper"), "Night Ferry, Salt");
  assert.equal(find("lume"), "Two Rivers");
  assert.equal(find("jazz"), "Salt, Two Rivers");
  assert.equal(find("harbour"), "The Last Boat");
  assert.equal(find("ferrao"), "Salt, Two Rivers"); // without its accent
  assert.equal(find("erry"), ""); // from the start of a word only
  assert.equal(find("fer"), "Night Ferry, Salt, Two Rivers");
  assert.equal(find('"fer"'), ""); // in quotes, to its end
  assert.equal(find('"paper lanterns"'), "Night Ferry");
});

test("all of the parts, not, and either", () => {
  assert.equal(find("paper night"), "Night Ferry, Salt");
  assert.equal(find("paper -salt"), "Night Ferry");
  assert.equal(find("genre:folk,jazz"), "Night Ferry, Two Rivers");
  assert.equal(find("-year:1900..2000"), "");
  assert.equal(find("").split(", ").length, 5);
});

test("someone, by any spelling, else by their words", () => {
  assert.equal(find('artist:"paper lanterns, the"'), "Night Ferry");
  assert.equal(find('artist:"ana ferrao"'), "Salt, Two Rivers"); // made, or a guest on
  assert.equal(find("artist:paper"), "Night Ferry, Salt");
  assert.equal(find('artist:"aero trio"'), "Nocturne");
  assert.equal(find('composer:"jose lume"'), "Two Rivers");
  assert.equal(find('artist:"jose lume"'), "");
  assert.equal(find('with:"rui prado"'), "The Last Boat");
  assert.equal(find("station:wqxd show:harbour"), "The Last Boat");
});

test("a genre is that genre; without such a one, those with the word", () => {
  assert.equal(find("genre:jazz"), "Two Rivers");
  assert.equal(find("genre:acid"), "Salt");
});

test("an album, a title, years, days, lengths, kinds, and what is missing", () => {
  assert.equal(find('album:"tide tables"'), "Night Ferry, Nocturne");
  assert.equal(find('album:"Night and Day"'), "Salt");
  assert.equal(find("title:night"), "Night Ferry");
  assert.equal(find("year:1976..1981"), "Night Ferry, Salt, Two Rivers");
  assert.equal(find("date:1981"), "Salt, Two Rivers");
  assert.equal(find("date:1981-04"), "Two Rivers");
  assert.equal(find("added:2004"), "Nocturne");
  assert.equal(find("length:..3:00"), "Nocturne, The Last Boat, Two Rivers");
  assert.equal(find("length:3:07"), "Night Ferry");
  assert.equal(find("format:FLAC"), "Salt");
  assert.equal(find("missing:genre"), "Nocturne, The Last Boat");
  assert.equal(find("missing:album"), "The Last Boat, Two Rivers");
  assert.equal(find("missing:cover -missing:album"), "Nocturne, Salt");
  assert.equal(find("missing:date"), "Night Ferry, Nocturne, Salt");
});

test("what was found once is not looked for again", () => {
  const first = search.part(qaudio.query.parse("ferry")[0]);
  assert.equal(search.part(qaudio.query.parse("-ferry")[0]), first);
  for (let k = 0; k < 60; k++) search.part(qaudio.query.parse(`word${k}`)[0]);
  assert.ok(search.kept.size <= 48);
});
