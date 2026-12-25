// What is suggested while a query is typed.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qaudio = load("core", "query", "store", "search", "values", "suggest");
const store = storeOf([
  { title: "Night Ferry", artist: "The Paper Lanterns", album: "Tide Tables", year: 1976, genres: ["Folk"], track: 1 },
  { title: "The Night Watchman", artist: "The Paper Lanterns", album: "Tide Tables", year: 1976, genres: ["Folk"], track: 2 },
  { title: "Salt", artist: "Paper Kites", guests: ["Ana Ferrão"], album: "Night & Day", year: 1981, genres: ["Night Music", "Funk"] },
  { title: "Two Rivers", artist: "Night Owls", composer: "José Lume", genres: ["Jazz"], date: 19810405 },
  { title: "Over the Night", artist: "Nightingale" },
], { words: { centre: ["artist", "artists"], recording: ["song", "songs"] } });
const suggestions = new qaudio.Suggestions(new qaudio.Search(store));
const texts = (text, at = text.length, alone) => suggestions.for(text, at, alone).map((one) => `${one.kind ?? one.field ?? "-"} ${one.text}`);

test("artists, albums and songs come first, then everything with the words, then values and fields", () => {
  assert.deepEqual(texts("night"), [
    "artist Night Owls", "artist Nightingale", "album Night & Day", "song Night Ferry", "song Over the Night", "song The Night Watchman",
    "- Everything with “night”", "genre Night Music",
  ]);
  assert.equal(texts("paper")[0], "artist The Paper Lanterns"); // of both, the one with more songs, and without its The
  assert.deepEqual(texts("gen").slice(-1), ["- genre:"]);
  assert.deepEqual(texts("jaz"), ["- Everything with “jaz”", "genre Jazz"]);
});

test("words of the title and of whoever made it, in one", () => {
  assert.deepEqual(texts("lanterns ferry"), ["song Night Ferry", "- Everything with “lanterns ferry”"]);
  assert.equal(texts("tide paper")[0], "album Tide Tables");
  assert.deepEqual(texts("ferrao"), ["artist Ana Ferrão", "- Everything with “ferrao”"]); // a guest
  assert.deepEqual(texts("lume"), ["- Everything with “lume”", "composer José Lume"]);
});

test("each says what it opens or plays", () => {
  const [owls] = suggestions.for("night owls", 10);
  assert.equal(store.names.name[owls.name], "Night Owls");
  const [day] = suggestions.for("night and day", 13).filter((one) => one.album !== undefined);
  assert.equal(day, undefined); // `&` is no word
  assert.equal(store.albums.title[suggestions.for("night day", 9)[0].album], "Night & Day");
  assert.equal(store.title(suggestions.for("night ferry", 11).find((one) => one.row !== undefined).row), "Night Ferry");
});

test("within a query, or with more than words, nothing is opened", () => {
  assert.deepEqual(texts("night", 5, false), ["- Everything with “night”", "genre Night Music"]);
  assert.deepEqual(texts("-night"), ["genre Night Music"]);
  assert.deepEqual(texts("genre:Folk nig"), ["genre Night Music"]);
});

test("a field's values, and what goes into the box", () => {
  const put = (text, at = text.length) => {
    const [{ from, to, insert }] = suggestions.for(text, at);
    return text.slice(0, from) + insert + text.slice(to);
  };
  assert.equal(put("genre:nig"), 'genre:"Night Music" ');
  assert.equal(put("genre:Folk,ja"), "genre:Folk,Jazz ");
  assert.equal(put("-artist:ana"), '-artist:"Ana Ferrão" ');
  assert.equal(put('artist:"paper la'), 'artist:"The Paper Lanterns" ');
  assert.equal(put("composer:lu ferry", 11), 'composer:"José Lume"  ferry');
  assert.deepEqual(texts("year:198"), ["year 1980s", "year 1981"]);
  assert.equal(put("year:1980"), "year:1980..1989 ");
  assert.equal(put("missing:c"), "missing:cover ");
  assert.deepEqual(texts("nothing:x"), []);
});

test("an empty box offers the fields the vault has", () => {
  const all = texts("");
  assert.ok(all.includes("- genre:") && all.includes("- composer:") && all.includes("- length:"));
  assert.ok(!all.includes("- station:") && !all.includes("- show:"));
});

test("a space at the end changes nothing", () => {
  assert.deepEqual(texts("night "), texts("night").filter((one) => !one.startsWith("genre")));
  assert.deepEqual(texts("  "), texts(""));
});
