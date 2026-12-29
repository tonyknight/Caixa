// What videos have in common, and their orders.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qvideo = load("core", "query", "store", "search", "values", "sort");
const store = storeOf([
  { title: "Night Ferry", artist: "The Paper Lanterns", date: 1976, genres: ["Folk"], length: 187, pictures: 11 },
  { title: "Älvdans", artist: "The Paper Lanterns", guests: ["Ana Ferrão", "The Paper Lanterns"], date: 1976, genres: ["Folk", "Acid Jazz"], length: 61, added: 20260301 },
  { title: "42", artist: "Ana Ferrão", date: 1981, genres: ["Jazz"], length: 300, added: 20260405, pictures: 1 },
  { title: "…", artist: "Ærø Trio", genres: [], length: 10 },
  { title: "Дом", artist: [], date: 19990101, genres: ["Jazz"], type: "mov", browser: 1 },
]);
const home = storeOf(
  [
    { title: "The boat", people: ["Ana Cruz", "Rui Prado"], subjects: "Lake House", date: 20040704, time: 66605 },
    { people: "Ana Cruz", tags: "Harbour", date: 20040704, time: 3600 },
    { title: "Tape" },
    { title: "Later", date: 20060101, people: "Ana Cruz" },
  ],
  { centre: "day" },
);
const all = store.order;
const of = (field, rows = all, from = store) => qvideo.among(from, rows, field).map(({ value, count }) => `${value} ${count}`);

test("who, genres, years and kinds, in the order of the alphabet", () => {
  assert.deepEqual(of("artist"), ["Ærø Trio 1", "Ana Ferrão 2", "The Paper Lanterns 2"]); // a guest who is the artist too is counted once
  assert.deepEqual(of("genre"), ["Acid Jazz 1", "Folk 2", "Jazz 2"]);
  assert.deepEqual(of("year"), ["1976 2", "1981 1", "1999 1"]);
  assert.deepEqual(of("format"), ["mp4 4", "mov 1"]);
  assert.deepEqual(of("browser"), ["yes 4", "no 1"]);
  assert.deepEqual(of("genre", [2]), ["Jazz 1"]);
  assert.deepEqual(of("artist", []), []);
  assert.deepEqual(qvideo.decades(qvideo.among(store, all, "year")).map((one) => [one.value, one.count]), [["1970s", 2], ["1980s", 1], ["1990s", 1]]);
});

test("the tags of home videos: people, subjects, and what nobody has said yet", () => {
  const some = (field) => of(field, home.order, home);
  assert.deepEqual(some("person"), ["Ana Cruz 3", "Rui Prado 1"]);
  assert.deepEqual(some("subject"), ["Lake House 1"]);
  assert.deepEqual(some("tag"), ["Ana Cruz 3", "Harbour 1", "Lake House 1", "Rui Prado 1"]);
  assert.deepEqual(some("with"), ["Ana Cruz 3", "Harbour 1", "Rui Prado 1"]);
  assert.deepEqual(some("browser"), []); // (nothing to ask, when every browser plays all of them)
  assert.deepEqual(qvideo.top(home, "person").top.map(({ value, many }) => [value, many]), [["Ana Cruz", 3], ["Rui Prado", 1]]);
  const said = { ...home, said: { ...home.said, views: ["years", "videos", "people", "subjects", "playlists"] } };
  Object.setPrototypeOf(said, qvideo.Store.prototype);
  assert.deepEqual(qvideo.howMany(said), { years: 2, videos: 4, people: 2, subjects: 1, questions: 2 }); // (what Harbour is, and when the last one was)
});

test("stills of several things, and what is new", () => {
  assert.deepEqual(qvideo.stillsOf(store, 1, all, (_, put) => put(0)), [[store.mark(2), store.mark(0)]]); // (those that have one, in the order of all)
  assert.deepEqual(Array.from(qvideo.arrived(store), (row) => store.title(row)), ["42", "Älvdans"]);
  assert.equal(qvideo.arrived(storeOf([{ title: "a", artist: "b" }])).length, 0); // all came on the first day
});

test("what was watched lately, most, and begun", () => {
  const some = storeOf(["a", "b", "c", "d"].map((title) => ({ title, artist: "x" })), {}, { plays: [1, 0, 7, 2], last: [30, 0, 10, 20], place: [0, 61, 0, 5], left: [40, 3, 0, 8] });
  const titles = (rows) => Array.from(rows, (row) => some.title(row)).join("");
  assert.equal(titles(qvideo.lately(some)), "adc");
  assert.equal(titles(qvideo.most(some, 2)), "cd");
  assert.equal(titles(qvideo.begun(some)), "db"); // (a was watched to its end)
});

test("any order, either way, and what is not known last", () => {
  const order = (sort, from = store) => Array.from(qvideo.sort.sorted(from, from.order, sort), (row) => from.title(row)).join(" ");
  assert.equal(order("title"), "42 Älvdans Night Ferry Дом …");
  assert.equal(order("-title"), "Дом Night Ferry Älvdans 42 …");
  assert.equal(order("artist"), "… 42 Älvdans Night Ferry Дом");
  assert.equal(order("year"), "Älvdans Night Ferry 42 Дом …");
  assert.equal(order("-year"), "Дом 42 Älvdans Night Ferry …");
  assert.equal(order("-length"), "42 Night Ferry Дом Älvdans …");
  assert.equal(order("genre"), "Älvdans Night Ferry 42 Дом …");
  assert.equal(order("nothing"), order(undefined));
  assert.equal(order("date", home), "Ana Cruz, Harbour The boat Later Tape");
  assert.equal(order("-date", home), "Later The boat Ana Cruz, Harbour Tape"); // with the time of the day
  assert.equal(order("artist", home), order("", home));
});

test("the letters of a list", () => {
  const rows = qvideo.sort.sorted(store, all, "title");
  assert.deepEqual(qvideo.sort.letters(rows.length, qvideo.sort.letterOf(store, rows, "title")), [["#", 0], ["A", 1], ["N", 2], ["Д", 3], ["…", 4]]);
  assert.equal(qvideo.sort.letterOf(store, rows, "length"), null);
  assert.equal(qvideo.sort.letterOf(home, home.order), null);
  const names = Array.from({ length: 5000 }, (_, k) => "abcdefghijklmnopqrstuvwxyz"[Math.floor(k / 193)]);
  const found = qvideo.sort.letters(names.length, (k) => qvideo.sort.letter(names[k]));
  assert.deepEqual(found, [...new Set(names)].map((one) => [one.toUpperCase(), names.indexOf(one)]));
  const many = Array.from({ length: 60 }, (_, k) => String.fromCodePoint(k < 26 ? 97 + k : 0x430 + k - 26));
  assert.deepEqual(qvideo.sort.letters(60, (k) => qvideo.sort.letter(many[k])).at(-1), ["…", 26]);
});

test("those with the most: by plays where enough were played, else by how many there are", () => {
  const some = (plays) => storeOf(
    [
      { title: "a", artist: "Ana", genres: ["Folk", "Jazz"] },
      { title: "b", artist: "Ana", genres: ["Folk"] },
      { title: "c", artist: "Ana", guests: ["Rui"], genres: ["Folk"] },
      { title: "d", artist: "Rui", genres: ["Jazz"] },
      { title: "e", artist: "Bo", genres: [] },
    ],
    {},
    plays && { plays },
  );
  const said = (store, field, most) => {
    const { by, all, top } = qvideo.top(store, field, most);
    return [by, all, top.map(({ value, many }) => `${value} ${many}`)];
  };
  assert.deepEqual(said(some(), "artist"), ["count", 3, ["Ana 3", "Bo 1", "Rui 1"]]); // (a guest is no reason)
  assert.deepEqual(said(some([1, 0, 1, 9, 0]), "artist"), ["count", 3, ["Ana 3", "Bo 1", "Rui 1"]]); // Bo was never played
  assert.deepEqual(said(some([1, 0, 1, 9, 0]), "artist", 2), ["plays", 3, ["Rui 9", "Ana 2"]]);
  assert.deepEqual(said(some([1, 0, 1, 9, 0]), "genre"), ["plays", 2, ["Jazz 10", "Folk 2"]]);
  assert.deepEqual(said(some(), "genre"), ["count", 2, ["Folk 3", "Jazz 2"]]);
});

test("the years for a chart: ten beside each other, and wider steps where there are many", () => {
  const years = (...all) => all.map(([value, count]) => ({ value: String(value), count }));
  assert.equal(qvideo.spread(years([1976, 4], [1981, 1])), null); // too few for one
  const { step, most, groups } = qvideo.spread(years([1976, 4], [1981, 7], [1998, 1]));
  assert.deepEqual([step, most, groups.map(({ name, years, count }) => [name, years, count])], [1, 7, [["1970s", [1970, 1979], 4], ["1980s", [1980, 1989], 7], ["1990s", [1990, 1999], 1]]]);
  assert.deepEqual(groups[1].bars[1], { name: "1981", years: [1981, 1981], count: 7 });
  const wide = qvideo.spread(years([1685, 2], [1689, 1], [1791, 3], [1976, 4]));
  assert.deepEqual([wide.step, wide.groups.map(({ name }) => name)], [10, ["1600s", "1700s", "1800s", "1900s"]]);
});

test("this day in other years", () => {
  const some = storeOf([{ title: "A", date: 20040704 }, { title: "B", date: 20040704, time: 3600 }, { title: "C", date: 19990704 }, { title: "D", date: 20100704 }, { title: "E", date: 20040700 }, { title: "F", date: 20040705 }, { title: "G" }], { centre: "day" });
  const on = (today) => qvideo.onThisDay(some, today).map(({ day, rows }) => [day, rows.length]);
  assert.deepEqual(on(20100704), [[20040704, 2], [19990704, 1]]); // not today itself, and the latest first
  assert.deepEqual(on(20110700), []);
  assert.deepEqual(on(20110706), []);
});
