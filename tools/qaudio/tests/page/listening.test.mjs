// What was done with the songs: added, played, stars.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qaudio = load("core", "query", "store", "search", "values", "sort", "suggest");
const minutes = (...day) => Math.floor((new Date(...day).getTime() - Date.UTC(2000, 0, 1)) / 60000); // (where the reader is)
const store = storeOf(
  [
    { title: "a", artist: "Ana Reis", album: "Fog", year: 1976, added: 20040301 },
    { title: "b", artist: "Ana Reis", album: "Fog", year: 1976, added: 20040301 },
    { title: "c", artist: "Olle Brandt", album: "Rain", year: 1980, added: 20050705 },
    { title: "d", artist: "Olle Brandt", added: 20050101 },
  ],
  {},
  { plays: [3, 57, 0, 12], stars: [45, 0, 50, 40], last: [minutes(2019, 4, 1, 23, 30), minutes(2026, 0, 1, 0, 30), 0, minutes(2010, 11, 31, 23, 59)], before: [1, minutes(2010, 5, 5)] },
);
const search = new qaudio.Search(store);
const found = (text) => [...search.find(qaudio.query.parse(text))].map((row) => store.title(row)).sort().join("");

test("asked for in the query", () => {
  assert.equal(found("plays:50.."), "b");
  assert.equal(found("plays:0"), "c");
  assert.equal(found("plays:1..12"), "ad");
  assert.equal(found("stars:4"), "ad"); // four and a half are four
  assert.equal(found("stars:5,0"), "bc");
  assert.equal(found("played:2010"), "bd"); // any time, not only the last
  assert.equal(found("played:2019-05-01"), "a"); // the reader's day
  assert.equal(found("played:2026"), "b");
  assert.equal(found("-played:..2100"), "c");
  assert.equal(found("added:2004"), "ab");
  assert.equal(found("heard:no added:2005-07"), "c");
});

test("in an order, what was never played last", () => {
  const order = (sort) => Array.from(qaudio.sort.sorted(store, store.order, sort), (row) => store.title(row)).join("");
  assert.equal(order("-plays"), "bdac");
  assert.equal(order("plays"), "adbc");
  assert.equal(order("-stars"), "cadb");
  assert.equal(order("-played"), "badc");
});

test("suggested with what there is", () => {
  const suggestions = new qaudio.Suggestions(search);
  const of = (text) => suggestions.for(text, text.length).map(({ text, about, count }) => [text, count, ...(about ? [about] : [])]);
  assert.deepEqual(of("plays:"), [["0", 1, "never played"], ["1..", 3, "played at all"], ["10..", 2], ["50..", 1]]);
  assert.deepEqual(of("stars:"), [["5", 1], ["4..", 3], ["3..", 3], ["0", 1, "without stars"]]);
  assert.deepEqual(of("added:"), [["2005", 2], ["2004", 2]]);
  assert.deepEqual(of("played:2"), [["2026", 1], ["2019", 1], ["2010", 1]]);
  assert.equal(suggestions.for("stars:4", 7)[0].insert, "4.. ");
  assert.deepEqual(new qaudio.Suggestions(new qaudio.Search(storeOf([{ title: "a", artist: "b" }]))).for("plays:", 6), []);
});

test("by the year they were added, and what was played most", () => {
  const years = qaudio.yearsAdded(store, store.order);
  assert.deepEqual(years.map(({ year, rows, plays, albums }) => [year, rows.length, plays, albums.map((one) => [store.albums.title[one.album], one.count, one.plays])]), [[2005, 2, 12, [["Rain", 1, 0]]], [2004, 2, 60, [["Fog", 2, 60]]]]);
  assert.deepEqual([...qaudio.most(store, store.order, 5)].map((row) => store.title(row)), ["b", "d", "a"]);
  assert.deepEqual([...qaudio.playsOf(store)], [60, 0]);
});

test("what was played lately, and what is played now", () => {
  const lately = () => qaudio.lately(store).map(({ album, row }) => (row === undefined ? store.albums.title[album] : store.title(row)));
  assert.deepEqual(lately(), ["Fog", "d"]);
  store.playedAt(2);
  search.forget("played");
  assert.deepEqual(lately(), ["Rain", "Fog", "d"]);
  assert.match(found(`played:${new Date().getFullYear()}`), /c/);
  store.playedAt(1, 5); // (that was long before)
  assert.match(found("played:2026"), /b/);
});
