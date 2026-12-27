// What recordings have in common, and their orders.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qaudio = load("core", "query", "store", "search", "values", "sort");
const store = storeOf([
  { title: "Night Ferry", artist: "The Paper Lanterns", album: "Tide Tables", year: 1976, genres: ["Folk"], length: 187, track: 2, cover: "a" },
  { title: "Älvdans", artist: "The Paper Lanterns", guests: ["Ana Ferrão", "The Paper Lanterns"], album: "Tide Tables", year: 1976, genres: ["Folk", "Acid Jazz"], length: 61, track: 1, cover: "a", added: 20260301 },
  { title: "42", artist: "Ana Ferrão", album: "Big Year", year: 1981, genres: ["Jazz"], length: 300, cover: "b", added: 20260405 },
  { title: "…", artist: "Ærø Trio", composer: "Ana Ferrão", genres: [], length: 10 },
  { title: "Дом", artist: [], date: 19990101, genres: ["Jazz"], kind: "flac" },
]);
const all = store.order;
const of = (field, rows = all) => qaudio.among(store, rows, field).map(({ value, count }) => `${value} ${count}`);

test("who, albums, genres, years and kinds, in the order of the alphabet", () => {
  assert.deepEqual(of("artist"), ["Ærø Trio 1", "Ana Ferrão 2", "The Paper Lanterns 2"]); // a guest who is the artist too is counted once
  assert.deepEqual(of("composer"), ["Ana Ferrão 1"]);
  assert.deepEqual(of("album"), ["Big Year 1", "Tide Tables 2"]);
  assert.deepEqual(of("genre"), ["Acid Jazz 1", "Folk 2", "Jazz 2"]);
  assert.deepEqual(of("year"), ["1976 2", "1981 1", "1999 1"]);
  assert.deepEqual(of("format"), ["mp3 4", "flac 1"]);
  assert.deepEqual(of("genre", [2]), ["Jazz 1"]);
  assert.deepEqual(of("artist", []), []);
  assert.deepEqual(qaudio.decades(qaudio.among(store, all, "year")).map((one) => [one.value, one.count]), [["1970s", 2], ["1980s", 1], ["1990s", 1]]);
});

test("covers of several things, and what is new", () => {
  assert.deepEqual(qaudio.coversOf(store, 1, all, (_, put) => put(0)), [["b", "a"]]);
  assert.deepEqual(qaudio.arrived(store).map((album) => store.albums.title[album]), ["Big Year", "Tide Tables"]);
  assert.deepEqual(qaudio.arrived(storeOf([{ title: "a", artist: "b", album: "c" }])), []); // all came on the first day
});

test("any order, either way, and what is not known last", () => {
  const order = (sort) => Array.from(qaudio.sort.sorted(store, all, sort), (row) => store.title(row)).join(" ");
  assert.equal(order("title"), "42 Älvdans Night Ferry Дом …");
  assert.equal(order("-title"), "… Дом Night Ferry Älvdans 42");
  assert.equal(order("artist"), "… 42 Älvdans Night Ferry Дом");
  assert.equal(order("album"), "42 Älvdans Night Ferry … Дом");
  assert.equal(order("-album"), "Älvdans Night Ferry 42 … Дом");
  assert.equal(order("year"), "Älvdans Night Ferry 42 Дом …");
  assert.equal(order("-year"), "Дом 42 Älvdans Night Ferry …");
  assert.equal(order("-length"), "42 Night Ferry Дом Älvdans …");
  assert.equal(order("genre"), "Älvdans Night Ferry 42 Дом …");
  assert.equal(order("nothing"), order(undefined));
});

test("the letters of a list", () => {
  const rows = qaudio.sort.sorted(store, all, "title");
  assert.deepEqual(qaudio.sort.letters(rows.length, qaudio.sort.letterOf(store, rows, "title")), [["#", 0], ["A", 1], ["N", 2], ["Д", 3], ["…", 4]]);
  assert.equal(qaudio.sort.letterOf(store, rows, "length"), null);
  const names = Array.from({ length: 5000 }, (_, k) => "abcdefghijklmnopqrstuvwxyz"[Math.floor(k / 193)]);
  const found = qaudio.sort.letters(names.length, (k) => qaudio.sort.letter(names[k]));
  assert.deepEqual(found, [...new Set(names)].map((one) => [one.toUpperCase(), names.indexOf(one)]));
  const many = Array.from({ length: 60 }, (_, k) => String.fromCodePoint(k < 26 ? 97 + k : 0x430 + k - 26));
  assert.deepEqual(qaudio.sort.letters(60, (k) => qaudio.sort.letter(many[k])).at(-1), ["…", 26]);
});

test("shows: by the year on the air, played lately, and new", () => {
  const store = storeOf([
    { title: "a", show: "The Harbour Watch", date: 19420617 },
    { title: "b", show: "The Harbour Watch", date: 19430105 },
    { title: "c", show: "Captain Nettle's Kitchen", date: 19430000, added: 20260501 },
    { title: "d", show: "The Harbour Watch" },
  ], { centre: "show" }, { last: [5, 9, 7, 0] });
  const name = (place) => store.names.name[place];
  assert.deepEqual(qaudio.onAir(store, store.order).map(({ year, count, shows }) => [year, count, ...shows.map((one) => [name(one.place), one.count])]), [
    [1942, 1, ["The Harbour Watch", 1]], [1943, 2, ["Captain Nettle's Kitchen", 1], ["The Harbour Watch", 1]], [0, 1, ["The Harbour Watch", 1]]]);
  assert.deepEqual(qaudio.lately(store).map(({ show }) => name(show)), ["The Harbour Watch", "Captain Nettle's Kitchen"]);
  assert.deepEqual(Array.from(qaudio.arrived(store), name), ["Captain Nettle's Kitchen"]);
  assert.deepEqual(Array.from(store.episodes(store.centre[0]), (row) => store.title(row)), ["a", "b", "d"]);
});

test("those with the most: by plays where enough were played, else by how many there are", () => {
  const some = (plays) => storeOf(
    [
      { title: "a", artist: "Ana", album: "One", genres: ["Folk", "Jazz"] },
      { title: "b", artist: "Ana", album: "One", genres: ["Folk"] },
      { title: "c", artist: "Ana", guests: ["Rui"], album: "Two", genres: ["Folk"] },
      { title: "d", artist: "Rui", album: "Six", genres: ["Jazz"] },
      { title: "e", artist: "Bo", genres: [] },
    ],
    {},
    plays && { plays },
  );
  const said = (store, field, most) => {
    const { by, all, top } = qaudio.top(store, field, most);
    return [by, all, top.map(({ value, many }) => `${value} ${many}`)];
  };
  assert.deepEqual(said(some(), "artist"), ["count", 3, ["Ana 3", "Bo 1", "Rui 1"]]); // (a guest is no reason)
  assert.deepEqual(said(some([1, 0, 1, 9, 0]), "artist"), ["count", 3, ["Ana 3", "Bo 1", "Rui 1"]]); // Bo was never played
  assert.deepEqual(said(some([1, 0, 1, 9, 0]), "artist", 2), ["plays", 3, ["Rui 9", "Ana 2"]]);
  assert.deepEqual(said(some([1, 0, 1, 9, 4]), "artist"), ["plays", 3, ["Rui 9", "Bo 4", "Ana 2"]]);
  assert.deepEqual(said(some([1, 0, 1, 9, 0]), "genre"), ["plays", 2, ["Jazz 10", "Folk 2"]]);
  assert.deepEqual(said(some([1, 0, 1, 9, 0]), "album"), ["plays", 3, ["Six 9", "One 1", "Two 1"]]);
  assert.deepEqual(said(some(), "genre"), ["count", 2, ["Folk 3", "Jazz 2"]]);
  assert.deepEqual(said(some(), "station"), ["count", 0, []]);
});

test("the years for a chart: ten beside each other, and wider steps where there are many", () => {
  const years = (...all) => all.map(([value, count]) => ({ value: String(value), count }));
  assert.equal(qaudio.spread(years([1976, 4], [1981, 1])), null); // too few for one
  const { step, most, groups } = qaudio.spread(years([1976, 4], [1981, 7], [1998, 1]));
  assert.deepEqual([step, most, groups.map(({ name, years, count }) => [name, years, count])], [1, 7, [["1970s", [1970, 1979], 4], ["1980s", [1980, 1989], 7], ["1990s", [1990, 1999], 1]]]);
  assert.deepEqual(groups[0].bars.map(({ count }) => count), [0, 0, 0, 0, 0, 0, 4, 0, 0, 0]);
  assert.deepEqual(groups[1].bars[1], { name: "1981", years: [1981, 1981], count: 7 });
  const wide = qaudio.spread(years([1685, 2], [1689, 1], [1791, 3], [1976, 4]));
  assert.deepEqual([wide.step, wide.groups.map(({ name }) => name)], [10, ["1600s", "1700s", "1800s", "1900s"]]);
  assert.deepEqual(wide.groups[0].bars[8], { name: "1680s", years: [1680, 1689], count: 3 });
  assert.equal(qaudio.spread(years([2, 1], [1791, 3], [1976, 4])).step, 100);
});
