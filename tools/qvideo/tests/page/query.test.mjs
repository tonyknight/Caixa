// The query: reading and writing.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load } from "./load.mjs";

const { query, QueryError } = load("core", "query");
const again = (text) => query.write(query.parse(text));

test("words, fields, quotes, not, and either", () => {
  const [word, not, artist] = query.parse('ferry -genre:jazz,folk artist:"The Paper Lanterns"');
  assert.deepEqual([word.field, word.values], [null, ["ferry"]]);
  assert.deepEqual([not.field, not.not, not.values], ["genre", true, ["jazz", "folk"]]);
  assert.deepEqual([artist.field, artist.values], ["artist", ["The Paper Lanterns"]]);
  for (const text of ['ferry -genre:jazz,folk artist:"The Paper Lanterns"', '"night ferry"', 'title:"Say \\"no\\""', "length:..3:00 plays:50.. year:1955..1965"]) assert.equal(again(text), text);
});

test("one way of writing", () => {
  assert.equal(again("year:1975-1979"), "year:1975..1979");
  assert.equal(again("Genre:Jazz   date:1942-6 & length:03:05 browser:NO"), "genre:Jazz date:1942-06 length:3:05 browser:no");
});

test("ranges", () => {
  assert.deepEqual(query.days("1942-06..1943"), { from: 19420601, to: 19431231, text: "1942-06..1943" });
  assert.deepEqual(query.years("1990.."), { from: 1990, to: Infinity, text: "1990.." });
  assert.deepEqual(query.lengths("20:00..1:00:00"), { from: 1200, to: 3600.999, text: "20:00..1:00:00" });
  assert.deepEqual(query.numbers("..3"), { from: 0, to: 3, text: "..3" });
});

test("what is wrong is said, and where", () => {
  const cases = [
    ["colour:blue", /There is no “colour”/, 0, 7],
    ["ferry artist:", /missing after “artist:”/, 6, 13],
    ['title:"night', /not closed/, 6, 12],
    ["genre:jazz,", /after the comma/, 10, 11],
    ["year:75", /A year is written/, 5, 7],
    ["year:1980..1970", /ends before/, 5, 15],
    ["date:1942-13", /A date is written/, 5, 12],
    ["length:3", /A length is written/, 7, 8],
    ["stars:many", /A number is written/, 6, 10],
    ["missing:sleep", /there can be date/, 8, 13],
  ];
  for (const [text, message, from, to] of cases) {
    assert.throws(() => query.parse(text), (error) => error instanceof QueryError && message.test(error.message) && error.from === from && error.to === to, text);
  }
});
