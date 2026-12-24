// The trees of the left panel, and what the search box suggests.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { HERE, load, storeOf } from "./load.mjs";

const qfoto = load("core", "query", "store", "search", "tree", "suggest");
const cases = JSON.parse(readFileSync(join(HERE, "../photos/queries.json"), "utf8"));

const HARD = [
  { tags: ["Places|France|Paris", "Places|France"], place: ["United States", "New York", "New York", null], camera: ["LG Electronics", "K10"] },
  { tags: ["France"], place: ["United States", "New York", "Albany", null], camera: ["LG", "K10"] },
  { tags: ["Trips|Places|France", "a/b"], place: ["United States", "Georgia", null, null], camera: ["SONY", "a/b"] },
  { tags: ["places|france|lyon"], place: ["Georgia", null, "Tbilisi", null], camera: ["SONY", null] },
  { tags: ["France|Paris"], place: [null, null, "Paris", null], camera: [null, "K10"] },
  { tags: ["Food"], place: ["France", null, "Paris", null] },
];

test("every entry's query finds as many photos as its count says", () => {
  for (const photos of [HARD, cases.photos]) {
    const store = storeOf(photos);
    const search = new qfoto.Search(store);
    const trees = new qfoto.Trees(store);
    for (const field of ["person", "tag", "place", "camera", "event"]) {
      const tree = trees.get(field);
      const counts = trees.count(field, store.byDate);
      tree.nodes.forEach((node, at) => {
        const text = qfoto.query.write([qfoto.query.pair(field, tree.value(at))]);
        const found = search.find(qfoto.query.parse(text));
        // (a photo at a place within a city counts for the city)
        assert.equal(found.length, counts[at], `${text}: ${tree.path(at).join(" > ")}`);
      });
    }
  }
});

test("a query is as short as it can be", () => {
  const trees = new qfoto.Trees(storeOf(HARD));
  const written = (field) => trees.get(field).nodes.map((_, at) => trees.get(field).value(at));
  assert.deepEqual(written("place"), ["United States", "New York", "United States/New York/New York", "Albany", "United States/Georgia", "/Georgia", "Tbilisi", "/Paris", "France", "France/Paris"]);
  assert.deepEqual(written("tag"), ["/Places", "/Places/France", "Places/France/Paris", "/France", "Trips", "Trips/Places", "Trips/Places/France", "a\\/b", "Places/France/lyon", "/France/Paris", "Food"]);
});

const suggested = (text, at = text.length, photos = cases.photos) => {
  const store = storeOf(photos);
  return new qfoto.Suggestions(new qfoto.Search(store), new qfoto.Trees(store)).for(text, at);
};
const after = (text, at) => {
  const [first] = suggested(text, at);
  return text.slice(0, first.from) + first.insert + text.slice(first.to);
};

test("first the fields, then what the library has", () => {
  assert.deepEqual(suggested("").map((one) => one.text), ["person:", "tag:", "place:", "camera:", "event:", "date:", "kind:", "missing:"]);
  assert.equal(after("pers"), "person:");
  assert.equal(after("beach -pers"), "beach -person:");
  assert.deepEqual(suggested("person:").map((one) => [one.text, one.count]), [["Ana Silva", 2], ["Rosa", 1], ["Sam", 1], ["Ana Silva Costa", 1]]);
  assert.equal(after("person:an"), 'person:"Ana Silva" ');
  assert.equal(after("person:silv"), 'person:"Ana Silva" ');
  assert.equal(after('person:"Ana s'), 'person:"Ana Silva" ');
  assert.equal(after("person:Rosa,sa kind:photo", 14), "person:Rosa,Sam  kind:photo");
  assert.equal(after("-ros"), "-person:Rosa ");
  assert.equal(after("lisb"), "tag:Places/Portugal/Lisbon ");
  assert.equal(after("tag:smi"), 'tag:"Smith, John" ');
  assert.equal(after("tag:ac"), "tag:Music/AC\\/DC ");
  assert.equal(after("missing:pl"), "missing:place ");
  assert.equal(after("date:20"), "date:2023 ");
  assert.equal(after("place:geor"), 'place:"United States/Georgia" ');
  assert.deepEqual(suggested("person:nobody"), []);
  assert.deepEqual(suggested("nofield:x"), []);
});

test("every suggestion taken is a query that can be read", () => {
  for (const text of ["a", "s", "p", "tag:", "place:", "event:", "camera:", "kind:", "missing:", "date:", '-"fam', "beach,s"]) {
    for (const one of suggested(text)) {
      const whole = text.slice(0, one.from) + one.insert + text.slice(one.to);
      if (!whole.endsWith(":")) assert.ok(qfoto.query.parse(whole).length, whole);
    }
  }
});
