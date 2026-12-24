// What each query finds, by the list in `queries.json`, and by counting another way in the database.
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, test } from "node:test";
import { HERE, load, pieces, python, storeOf } from "./load.mjs";

const qfoto = load("core", "query", "store", "search");
const cases = JSON.parse(readFileSync(join(HERE, "../photos/queries.json"), "utf8"));
const folder = mkdtempSync(join(tmpdir(), "qfoto-"));
after(() => rmSync(folder, { recursive: true, force: true }));

const found = (search, text) => [...search.find(qfoto.query.parse(text))];

test("each query finds the photos its list says", () => {
  const search = new qfoto.Search(storeOf(cases.photos));
  for (const [text, expected] of cases.queries) {
    assert.equal(found(search, text).sort((a, b) => a - b).join(" "), expected, text);
  }
  // Again, now that parts are kept; and what is found is in the order of the dates.
  for (const [text, expected] of cases.queries.toReversed()) assert.equal(found(search, text).length, expected.split(" ").filter(Boolean).length, text);
  assert.deepEqual(found(search, ""), [0, 1, 7, 5, 4, 3, 2, 6]);
  assert.deepEqual(found(search, "family"), [0, 1, 4]);
});

test("a person is found by any of their names, once they are known", () => {
  const search = new qfoto.Search(storeOf(cases.photos));
  assert.deepEqual(found(search, "person:Rosa"), [0]);
  const names = new Set(["rosa", "sam"]);
  for (const name of names) search.sameAs.set(name, names);
  search.values.clear();
  search.forget("person");
  assert.deepEqual(found(search, "person:Rosa"), [0, 1]);
});

test("in a large library each result matches a count of the database", () => {
  python("tests/big_library.py", join(folder, "big"), "--photos", "6000", "--pictures", "0");
  const { manifest, pieces: all } = pieces(join(folder, "big"));
  const store = new qfoto.Store(manifest.photos);
  for (const piece of all) store.add(piece);
  const search = new qfoto.Search(store.finish());
  const named = (sql) => `photo_id IN (SELECT photo_id FROM ${sql})`;
  const people = "cx_photo_person JOIN cx_person USING (person_id) WHERE person_name";
  const tags = "cx_photo_tag JOIN cx_tag USING (tag_id) WHERE tag_path";
  const day = "substr(cx_date_taken, 1, 10)";
  const queries = {
    "person:\"Ana Silva\"": named(`${people} = 'Ana Silva'`),
    "person:\"Ana Silva\",\"Rosa Marsh\" kind:photo": `${named(`${people} IN ('Ana Silva', 'Rosa Marsh')`)} AND media_kind = 'photo'`,
    "tag:Places/France": named(`${tags} = 'Places|France' OR tag_path GLOB 'Places|France|*'`),
    "tag:Places -tag:France": `${named(`${tags} GLOB 'Places*'`)} AND NOT ${named(`${tags} GLOB 'Places|France*'`)}`,
    "place:France": "cx_country = 'France'",
    "place:\"Town 3\"": "cx_city = 'Town 3'",
    "camera:Apple": "cx_camera_make = 'Apple'",
    "camera:\"iPhone 6\"": "cx_camera_model = 'iPhone 6'",
    "date:2019": "cx_date_taken_year = 2019",
    "date:1990..1999": "cx_date_taken_year BETWEEN 1990 AND 1999",
    "date:2010-06..2012-02": `${day} BETWEEN '2010-06-01' AND '2012-02-29'`,
    "date:2015..": "cx_date_taken_year >= 2015",
    "kind:video": "media_kind = 'video'",
    "missing:date": "cx_date_taken IS NULL",
    "missing:caption": "cx_caption IS NULL",
    "missing:position": "cx_latitude IS NULL",
    "missing:person -missing:tag": `NOT ${named("cx_photo_person")} AND (${named("cx_photo_tag")} OR ${named("cx_photo_keyword")})`,
    "area:36,-10,42,-5": "round(cx_latitude, 5) BETWEEN 36 AND 42 AND round(cx_longitude, 5) BETWEEN -10 AND -5",
    "\"beach\" missing:tag missing:person": `(' ' || lower(coalesce(cx_caption, '')) || ' ' GLOB '* beach *' OR ' ' || lower(coalesce(cx_event, '')) || ' ' GLOB '* beach *' OR ' ' || lower(coalesce(cx_headline, '')) || ' ' GLOB '* beach *') AND NOT ${named("cx_photo_person")} AND NOT ${named("cx_photo_tag")} AND NOT ${named("cx_photo_keyword")}`,
  };
  const counts = JSON.parse(
    python("-c", `
import json, sqlite3, sys
run = sqlite3.connect(sys.argv[1]).execute
print(json.dumps([[i for (i,) in run("SELECT photo_id FROM cx_photo WHERE (" + one + ") ORDER BY 1")] for one in json.loads(sys.argv[2])]))
`, join(folder, "big/.qfoto/data/qfoto.db"), JSON.stringify(Object.values(queries))),
  );
  Object.keys(queries).forEach((text, k) => {
    const ids = found(search, text).map((row) => store.id[row]).sort((a, b) => a - b);
    assert.deepEqual(ids, counts[k], text);
    assert.ok(counts[k].length > 0 && counts[k].length < 6000, `${text}: ${counts[k].length}`);
  });
});
