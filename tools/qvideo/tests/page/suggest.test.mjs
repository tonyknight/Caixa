// What is suggested while a query is typed.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qvideo = load("core", "query", "store", "search", "values", "rows", "tiles", "grid", "suggest");
const store = storeOf([
  { title: "Night Ferry", artist: "The Paper Lanterns", date: 1976, genres: ["Folk"] },
  { title: "The Night Watchman", artist: "The Paper Lanterns", date: 1976, genres: ["Folk"] },
  { title: "Salt", artist: "Paper Kites", guests: ["Ana Ferrão"], date: 1981, genres: ["Night Music", "Funk"], browser: 0 },
  { title: "Two Rivers", artist: "Night Owls", genres: ["Jazz"], date: 19810405 },
  { title: "Over the Night", artist: "Nightingale" },
]);
const home = storeOf(
  [
    { title: "The boat", people: ["Ana Cruz", "Rui Prado"], subjects: "Lake House", date: 20040704, time: 66605 },
    { people: "Ana Cruz", tags: "Lakeside", date: 20040810, caption: "On the ferry" },
    { title: "Tape" },
  ],
  { centre: "day" },
);
const [suggestions, at_home] = [store, home].map((one) => new qvideo.Suggestions(new qvideo.Search(one)));
const texts = (text, at = text.length, alone, of = suggestions) => of.for(text, at, alone).map((one) => `${one.kind ?? one.field ?? "-"} ${one.text}`);

test("artists and videos come first, then everything with the words, then values and fields", () => {
  assert.deepEqual(texts("night"), [
    "artist Night Owls", "artist Nightingale", "video Night Ferry", "video Over the Night", "video The Night Watchman",
    "- Everything with “night”", "genre Night Music",
  ]);
  assert.equal(texts("paper")[0], "artist The Paper Lanterns"); // of both, the one with more videos, and without its The
  assert.deepEqual(texts("gen").slice(-1), ["- genre:"]);
  assert.deepEqual(texts("jaz"), ["- Everything with “jaz”", "genre Jazz"]);
  assert.deepEqual(texts("lanterns ferry"), ["video Night Ferry", "- Everything with “lanterns ferry”"]);
  assert.deepEqual(texts("ferrao"), ["artist Ana Ferrão", "- Everything with “ferrao”"]); // a guest
});

test("at home: people, subjects, and tags nobody has said anything of", () => {
  const some = (text) => texts(text, undefined, undefined, at_home);
  assert.deepEqual(some("ana"), ["person Ana Cruz", "- Everything with “ana”"]);
  assert.deepEqual(some("lake"), ["subject Lake House", "tag Lakeside", "- Everything with “lake”"]);
  assert.deepEqual(some("boat"), ["video The boat", "- Everything with “boat”"]);
  assert.deepEqual(some("with:"), ["with Ana Cruz", "with Lakeside", "with Rui Prado"]);
  assert.deepEqual(some("missing:"), ["missing date", "missing year", "missing title", "missing tag"]); // (nothing of artists, whom none of them has)
  const fields = some("");
  assert.ok(fields.includes("- with:") && fields.includes("- date:"));
  assert.ok(!fields.includes("- artist:") && !fields.includes("- genre:") && !fields.includes("- plays:"));
});

test("each says what it opens or plays", () => {
  const [owls] = suggestions.for("night owls", 10);
  assert.equal(store.names.name[owls.name], "Night Owls");
  assert.equal(store.title(suggestions.for("night ferry", 11).find((one) => one.row !== undefined).row), "Night Ferry");
  const [ana] = at_home.for("ana", 3);
  assert.equal(home.tags.name[ana.tag], "Ana Cruz");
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
  assert.equal(put("genre:fu ferry", 8), "genre:Funk  ferry");
  assert.deepEqual(texts("year:198"), ["year 1980s", "year 1981"]);
  assert.equal(put("year:1980"), "year:1980..1989 ");
  assert.equal(put("missing:g"), "missing:genre ");
  assert.deepEqual(texts("browser:"), ["browser yes", "browser no"]);
  assert.deepEqual(texts("nothing:x"), []);
});

test("an empty box offers the fields the vault has, and a space at the end changes nothing", () => {
  const all = texts("");
  assert.ok(all.includes("- genre:") && all.includes("- length:") && all.includes("- browser:"));
  assert.ok(!all.includes("- with:") && !all.includes("- tag:") && !all.includes("- plays:"));
  assert.deepEqual(texts("night "), texts("night").filter((one) => !one.startsWith("genre")));
  assert.deepEqual(texts("  "), texts(""));
});
