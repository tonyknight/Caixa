// What a query finds, against a count of the same by SQL, and every value of a field against its query.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { load, python, reader } from "./load.mjs";

const qvideo = load("core", "query", "store", "search", "values");

/** A word at its start, or after a space or another sign. */
const has = (column, word) => `(' ' || replace(replace(lower(${column}), '-', ' '), '''', ' ')) LIKE '% ${word}%'`;
const WHO = (where) => `video_id IN (SELECT video_id FROM cx_credit JOIN cx_name USING (name_id) WHERE ${where})`;
const TAG = (where) => `video_id IN (SELECT video_id FROM cx_video_tag JOIN cx_tag USING (tag_id) WHERE ${where})`;
const GENRE = (where) => `video_id IN (SELECT video_id FROM cx_video_genre JOIN cx_genre USING (genre_id) WHERE ${where})`;
const ANYWHERE = (word) => `(${has("coalesce(cx_title, '')", word)} OR ${WHO(has("name", word))} OR ${TAG(has("tag", word))} OR ${GENRE(has("genre", word))})`;
const HEARD = (where) => `film_sha256 IN (SELECT film_sha256 FROM cx_listening WHERE ${where})`;
const YEAR = "substr(cx_date, 1, 4)";

/** `$artist`, `$guest`, `$person`, `$subject` and `$genre` are the first of the vault. */
const QUERIES = {
  music: [
    ["", "1"], ["silver", ANYWHERE("silver")], ["salt un", `${ANYWHERE("salt")} AND ${ANYWHERE("un")}`], ["-river", `NOT ${ANYWHERE("river")}`],
    ["title:ferry", has("cx_title", "ferry")], ['artist:"$artist"', WHO("name = '$artist'")], ['artist:"$guest"', WHO("name = '$guest'")],
    ['genre:"$genre"', GENRE("genre = '$genre'")], ['-genre:"$genre" year:1970..1989', `NOT ${GENRE("genre = '$genre'")} AND ${YEAR} BETWEEN '1970' AND '1989'`],
    ["year:1985,1990", `${YEAR} IN ('1985', '1990')`], ["year:1985-1989", `${YEAR} BETWEEN '1985' AND '1989'`], ["year:..1980", `${YEAR} <= '1980'`],
    ["length:3:20", "length_seconds >= 200 AND length_seconds < 201"], ["length:4:00..", "length_seconds >= 240"], ["format:mp4", "file_type = 'mp4'"], ["browser:no", "plays <> 'yes'"],
    ["plays:0", `NOT ${HEARD("plays > 0")}`], ["plays:5..", HEARD("plays >= 5")], ["stars:4..", HEARD("stars >= 4")], ["played:2024", HEARD("last_played_at LIKE '2024%'")],
    ["missing:genre", "video_id NOT IN (SELECT video_id FROM cx_video_genre)"], ["missing:year", "cx_date IS NULL"], ["added:2000..", "added_at >= '2000'"],
  ],
  home: [
    ["", "1"], ['with:"$person"', TAG("tag = '$person'")], ['tag:"$subject"', TAG("tag = '$subject'")], ['with:"$person" -tag:"$subject"', `${TAG("tag = '$person'")} AND NOT ${TAG("tag = '$subject'")}`],
    ["$word", ANYWHERE("$word")], ["date:2015-07", "cx_date LIKE '2015-07%'"], ["date:2015-07..2016-02", "cx_date >= '2015-07' AND cx_date < '2016-03' AND length(cx_date) > 4"],
    ["year:2010..2014", `${YEAR} BETWEEN '2010' AND '2014'`], ["missing:date", "length(coalesce(cx_date, '')) < 10"], ["missing:tag", "video_id NOT IN (SELECT video_id FROM cx_video_tag)"],
  ],
};

const MAKE = `
import json, sys
from pathlib import Path
sys.path.insert(0, "tests")
import large_video_vault
from qvideo import index
from qvideo.vault import Vault
with Vault.open(large_video_vault.build(Path(sys.argv[1]), sys.argv[2], 900)) as vault:
    index.write(vault)
    ask = vault.database.execute
    one = lambda sql: (ask(sql).fetchone() or [None])[0]
    who = "SELECT name FROM cx_credit JOIN cx_name USING (name_id) WHERE role = '%s' AND name NOT LIKE '%%''%%' ORDER BY video_id LIMIT 1"
    tag = "SELECT tag FROM cx_tag JOIN cx_video_tag USING (tag_id) WHERE kind = '%s' AND tag NOT LIKE '%%''%%' ORDER BY video_id LIMIT 1"
    known = {role: one(who % role) for role in ("artist", "guest")} | {kind: one(tag % kind) for kind in ("person", "subject")}
    known["genre"] = one("SELECT genre FROM cx_genre WHERE genre NOT LIKE '%''%' LIMIT 1")
    known["word"] = (known["person"] or "x").split()[0].lower()
    counts = []
    for where in json.loads(sys.argv[3]):
        for name, value in known.items():
            where = where.replace("$" + name, value or "")
        counts.append(one(f"SELECT count(*) FROM cx_video WHERE {where}"))
    print(json.dumps([str(vault.root), known, counts]))
`;

const folder = mkdtempSync(join(tmpdir(), "qvideo-"));
after(() => rmSync(folder, { recursive: true, force: true }));
const vaults = {};
before(() => {
  for (const [purpose, queries] of Object.entries(QUERIES)) {
    const [root, known, counts] = JSON.parse(python("-c", MAKE, folder, purpose, JSON.stringify(queries.map(([, sql]) => sql))));
    const read = reader(root);
    const said = read("manifest");
    const store = new qvideo.Store(said);
    store.setNames(read("names"));
    store.setTags(read("tags"));
    for (const [number] of said.videos) store.add(read(`videos/${number}`));
    const place = new Map(said.videos.map(([number], k) => [number, k]));
    for (const [number] of said.listening) store.addListening(place.get(number), read(`listening/${number}`));
    const search = new qvideo.Search(store.finish());
    vaults[purpose] = { store, known, counts, found: (text) => search.find(qvideo.query.parse(text)).length };
  }
});

for (const [purpose, queries] of Object.entries(QUERIES)) {
  test(`${purpose}: each query finds as many as SQL counts`, () => {
    const { known, counts, found } = vaults[purpose];
    queries.forEach(([text], k) => {
      const query = text.replace(/\$(\w+)/g, (_, name) => known[name]);
      assert.equal(found(query), counts[k], `${query}: ${counts[k]} by SQL`);
    });
    assert.ok(counts.filter(Boolean).length >= queries.length - 4, `too few of them find anything: ${counts}`);
  });
}

test("whoever and whatever there is, has as many as its query finds", () => {
  for (const [purpose, fields] of [["music", ["artist", "genre", "year", "format", "added"]], ["home", ["with", "tag", "year"]]]) {
    const { store, found } = vaults[purpose];
    for (const field of fields) {
      const all = qvideo.among(store, store.order, field);
      assert.ok(all.length, field);
      for (const { value, count } of all) assert.equal(found(qvideo.query.writePart(qvideo.query.pair(field, value))), count, `${field} ${value}`);
    }
  }
});
