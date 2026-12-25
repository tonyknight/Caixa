// What a query finds, against a count of the same by SQL, and every value of a field against its query.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { load, python, reader } from "./load.mjs";

const qaudio = load("core", "query", "store", "search", "values");

const WHO = (roles, where) => `recording_id IN (SELECT recording_id FROM cx_credit JOIN cx_name USING (name_id) WHERE role IN (${roles}) AND ${where})`;
const SHARED = `recording_id IN (SELECT recording_id FROM cx_recording_genre JOIN cx_genre USING (genre_id) WHERE genre = `;
const ALBUM = (where) => `release_id IN (SELECT release_id FROM cx_release WHERE ${where})`;
/** A word at its start, or after a space or another sign. */
const has = (column, word) => `(' ' || replace(replace(lower(${column}), '-', ' '), '''', ' ')) LIKE '% ${word}%'`;
const ANYWHERE = (word) => `(${has("cx_title", word)} OR ${WHO("'artist','guest','composer'", has("name", word))} OR ${ALBUM(has("cx_album", word))} OR recording_id IN (SELECT recording_id FROM cx_recording_genre JOIN cx_genre USING (genre_id) WHERE ${has("genre", word)}))`;

/** `$artist`, `$guest`, `$composer`, `$album` and `$genre` are the first of the vault. */
const QUERIES = [
  ["", "1"],
  ["silver", ANYWHERE("silver")],
  ["salt un", `${ANYWHERE("salt")} AND ${ANYWHERE("un")}`],
  ["-river", `NOT ${ANYWHERE("river")}`],
  ["title:goodbye", has("cx_title", "goodbye")],
  ['artist:"$artist"', WHO("'artist','guest'", "name = '$artist'")],
  ['artist:"$guest"', WHO("'artist','guest'", "name = '$guest'")],
  ['with:"$composer"', WHO("'artist','guest','composer'", "name = '$composer'")],
  ['composer:"$composer"', WHO("'composer'", "name = '$composer'")],
  ['album:"$album"', ALBUM("cx_album = '$album'")],
  ['genre:"$genre"', `${SHARED}'$genre')`],
  ['-genre:"$genre" year:1970..1989', `NOT ${SHARED}'$genre') AND substr(cx_date, 1, 4) BETWEEN '1970' AND '1989'`],
  ["year:1975,1980", "substr(cx_date, 1, 4) IN ('1975', '1980')"],
  ["year:1975-1979", "substr(cx_date, 1, 4) BETWEEN '1975' AND '1979'"],
  ["year:..1960", "substr(cx_date, 1, 4) <= '1960'"],
  ["length:0:04", "length_seconds >= 4 AND length_seconds < 5"],
  ["length:0:10..", "length_seconds >= 10"],
  ["format:mp3", "sound_kind = 'mp3'"],
  ["missing:album", "release_id IS NULL"],
  ["missing:date", "length(coalesce(cx_date, '')) < 10"],
  ["added:2000..", "added_at >= '2000'"],
];

const MAKE = `
import json, sys
from pathlib import Path
sys.path.insert(0, "tests")
import large_vault
from qaudio import index
from qaudio.vault import Vault
with Vault.open(large_vault.build(Path(sys.argv[1]), 900, 60)) as vault:
    index.write(vault)
    one = lambda sql: vault.database.execute(sql).fetchone()[0]
    who = "SELECT name FROM cx_credit JOIN cx_name USING (name_id) WHERE role = '%s' AND name NOT LIKE '%%''%%' ORDER BY recording_id LIMIT 1"
    known = {role: one(who % role) for role in ("artist", "guest", "composer")}
    known["album"] = one("SELECT cx_album FROM cx_release WHERE cx_album NOT LIKE '%''%' LIMIT 1")
    known["genre"] = one("SELECT genre FROM cx_genre WHERE genre NOT LIKE '%''%' LIMIT 1")
    counts = []
    for where in json.loads(sys.argv[2]):
        for name, value in known.items():
            where = where.replace("$" + name, value)
        counts.append(one(f"SELECT count(*) FROM cx_recording WHERE {where}"))
    print(json.dumps([known, counts]))
`;

let folder, store, search, known, counts;
before(() => {
  folder = mkdtempSync(join(tmpdir(), "qaudio-"));
  [known, counts] = JSON.parse(python("-c", MAKE, folder, JSON.stringify(QUERIES.map(([, sql]) => sql))));
  const read = reader(join(folder, "Audio/Music"));
  const said = read("manifest");
  store = new qaudio.Store(said);
  store.setNames(read("names"));
  store.setAlbums(read("albums"));
  for (const [number] of said.songs) store.add(read(`songs/${number}`));
  search = new qaudio.Search(store.finish());
});
after(() => rmSync(folder, { recursive: true, force: true }));

const found = (text) => search.find(qaudio.query.parse(text)).length;

test("each query finds as many as SQL counts", () => {
  QUERIES.forEach(([text], k) => {
    const query = text.replace(/\$(\w+)/, (_, name) => known[name]);
    assert.equal(found(query), counts[k], `${query}: ${counts[k]} by SQL`);
  });
  assert.ok(counts.filter(Boolean).length > 17, `too few of them find anything: ${counts}`);
});

test("whoever and whatever there is, has as many as its query finds", () => {
  for (const field of ["artist", "composer", "genre", "year", "format"]) {
    const all = qaudio.among(store, store.order, field);
    assert.ok(all.length, field);
    for (const { value, count } of all) assert.equal(found(qaudio.query.writePart(qaudio.query.pair(field, value))), count, `${field} ${value}`);
  }
});
