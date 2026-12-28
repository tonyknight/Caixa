// What the page knows, against what the database has.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { load, python, reader, storeOf } from "./load.mjs";

const qaudio = load("core", "store");
let folder;
let store;
let songs;

const MAKE = `
import json, sys
from pathlib import Path
sys.path.insert(0, "tests")
import large_vault
from qaudio import index
from qaudio.vault import Vault
index.SONGS = 100  # so that there are several pieces
with Vault.open(large_vault.build(Path(sys.argv[1]), 350, 25)) as vault:
    index.write(vault)
    print(json.dumps(vault.database.execute(
        "SELECT cx_title, sound_sha256, file_path, cx_album, (SELECT name FROM cx_name WHERE name_id = a.name_id), a.cx_year,"
        " cx_track_number, length_seconds, r.cover, (SELECT group_concat(name, '|') FROM (SELECT name FROM cx_credit c JOIN cx_name USING (name_id)"
        " WHERE c.recording_id = r.recording_id ORDER BY role = 'composer', role = 'guest')) FROM cx_recording r JOIN cx_release a USING (release_id)"
        " JOIN cx_name n ON n.name_id = a.name_id ORDER BY lower(replace(n.sort_name, '''', '')), a.cx_year, lower(a.cx_album), cx_track_number").fetchall()))
`;

before(() => {
  folder = mkdtempSync(join(tmpdir(), "qaudio-"));
  songs = JSON.parse(python("-c", MAKE, folder));
  const read = reader(join(folder, "Audio/Music"));
  const said = read("manifest");
  store = new qaudio.Store(said, "Music");
  store.setNames(read("names"));
  store.setAlbums(read("albums"));
  for (const [number] of said.songs) store.add(read(`songs/${number}`));
  store.finish();
});
after(() => rmSync(folder, { recursive: true, force: true }));

test("every song, in the order of artists, years and tracks", () => {
  assert.equal(store.starts.length, 4);
  assert.equal(store.order.length, songs.length);
  songs.forEach(([title, sound, path, album, artist, year, track, length, cover, who], k) => {
    const row = store.order[k];
    assert.equal(store.title(row), title);
    assert.equal(store.mark(row), sound.slice(0, 16));
    assert.equal(store.find(sound), row);
    assert.equal(store.path(row), path);
    assert.equal(store.albums.title[store.album[row]], album);
    assert.equal(store.owner(store.album[row]), artist);
    assert.equal(store.date[row], year * 10000);
    assert.equal(store.track[row], track);
    assert.equal(store.length[row], length);
    assert.equal(store.picture(store.cover(row)), `Music/.qaudio/covers/${cover}-s.jpg`);
    assert.deepEqual(store.who(row).map(({ name }) => store.names.name[name]), who.split("|"));
  });
});

test("what belongs to an artist and to an album", () => {
  const artist = store.named(songs[0][4]);
  const own = songs.filter((song) => song[9].split("|")[0] === songs[0][4]);
  assert.deepEqual([...store.of(artist)].map((row) => store.title(row)).slice(0, own.length), own.map((song) => song[0]));
  const album = store.titled(songs[0][3], songs[0][4]);
  assert.deepEqual([...store.inAlbum.of(album)].map((row) => store.title(row)), songs.filter((song) => song[3] === songs[0][3]).map((song) => song[0]));
  assert.ok(store.albums.by.of(artist).includes(album));
});

test("without a picture of their own, a cover stands for someone", () => {
  const some = storeOf([
    { title: "Salt", artist: "Ana Reis", album: "Night Ferry", cover: "aaaa" },
    { title: "Rain", artist: "Rui Prado", album: "Harbour Hits", of: null, cover: "bbbb" },
    { title: "Fog", artist: "Ana Reis", guests: ["Ines Lobo"], album: "Night Ferry", cover: "aaaa" },
    { title: "Rope", artist: "Tomas Vale", album: "Tides" },
    { title: "Mist", artist: "Eva Sol", album: "Best of Eva Sol", release: "album; compilation", year: 1970, cover: "dddd" },
    { title: "Mist", artist: "Eva Sol", album: "Early", year: 1980, cover: "eeee" },
    { title: "Dew", artist: "Olle Brandt", guests: ["Noor Aziz"], album: "Best of Olle", release: "compilation", cover: "ffff" },
    { title: "Reed", artist: "Mia Lund", album: "Harbour Hits", of: null, cover: "bbbb" },
  ], { stands: { 8: "9999" } });
  const cover = (name) => some.standsFor(some.named(name));
  assert.equal(cover("Ana Reis"), "aaaa"); // of an album of theirs
  assert.equal(cover("Rui Prado"), ""); // only on an album of many artists
  assert.equal(cover("Eva Sol"), "eeee"); // an album before a collection
  assert.equal(cover("Olle Brandt"), "ffff"); // there is only a collection, and it is theirs alone
  assert.equal(cover("Noor Aziz"), ""); // a guest, on a collection
  assert.equal(cover("Mia Lund"), "9999"); // of an album of theirs that was looked up
  assert.equal(cover("Ines Lobo"), "aaaa"); // of one they are a guest on
  assert.equal(cover("Tomas Vale"), "");
  some.setPictures(some.named("Tomas Vale"), { covers: [[some.albums.ids[2], "cccc"]] });
  assert.equal(cover("Tomas Vale"), "cccc");
});

test("a name is found however it is written", () => {
  const some = storeOf([{ title: "Salt", artist: "The Paper Lanterns", album: "Night Ferry" }, { title: "Rain", artist: "Ærø & Søn" }, { title: "Fog", artist: "!!!" }]);
  for (const name of ["The Paper Lanterns", "paper lanterns", "Paper Lanterns, The", "PAPER-LANTERNS"]) assert.equal(some.names.name[some.named(name)], "The Paper Lanterns", name);
  assert.equal(some.names.name[some.named("aero and son")], "Ærø & Søn");
  assert.equal(some.names.name[some.named("!!!")], "!!!");
  assert.equal(some.named("Nobody"), -1);
  assert.equal(some.titled("night ferry", "The Paper Lanterns"), 0);
  assert.equal(some.titled("night ferry", "!!!"), -1);
});

test("albums by year, songs by disc and track, songs without an album last, many artists after all", () => {
  const some = storeOf([
    { title: "loose", artist: "Ana" },
    { title: "b2", artist: "Ana", album: "Later", year: 1990, disc: 2, track: 1 },
    { title: "b1", artist: "Ana", album: "Later", year: 1990, disc: 1, track: 7 },
    { title: "various", artist: "Aaa", album: "Many", of: null },
    { title: "a", artist: "Ana", album: "Sooner", year: 1980 },
    { title: "z", artist: "Zeno" },
  ]);
  assert.deepEqual([...some.order].map((row) => some.title(row)), ["a", "b1", "b2", "loose", "z", "various"]);
  assert.equal(some.owner(some.album[3]), "Various Artists");
});

test("episodes by show and date", () => {
  const some = storeOf(
    [{ title: "third", show: "The Watch", date: 19430105 }, { title: "undated", show: "The Watch" }, { title: "second", show: "The Watch", date: 19420617 }, { title: "other", show: "A Kitchen" }],
    { centre: "show" },
  );
  assert.deepEqual([...some.order].map((row) => some.title(row)), ["other", "second", "third", "undated"]);
});

test("episodes of one date, and those without one, by their titles", () => {
  const some = storeOf(
    [{ title: "The Lamp", show: "The Watch", track: 1 }, { title: "Fog", show: "The Watch", date: 19420000, track: 9 }, { title: "A Bell", show: "The Watch", track: 7 }, { title: "Élan", show: "The Watch", date: 19420000, track: 2 }, { title: "Zero", show: "The Watch", date: 19410000 }],
    { centre: "show" },
  );
  assert.deepEqual([...some.order].map((row) => some.title(row)), ["Zero", "Élan", "Fog", "A Bell", "The Lamp"]);
});

test("the picture that its files have stands for a show, and for its episodes without one", () => {
  const some = storeOf(
    [{ title: "One", show: "The Watch", album: "A Box", of: null, cover: "1111" }, { title: "Two", show: "The Watch" }, { title: "Three", show: "A Kitchen" }],
    { centre: "show", stands: { 1: "2222" } },
  );
  const [watch, kitchen] = ["The Watch", "A Kitchen"].map((name) => some.named(name));
  assert.deepEqual([some.names.ids[watch], some.standsFor(watch), some.standsFor(kitchen)], [1, "2222", ""]);
  assert.deepEqual([0, 1, 2].map((row) => some.cover(row)), ["1111", "2222", ""]);
});

test("everything as loud as the vault's setting, and an album's quiet songs quiet", () => {
  const some = storeOf(
    [{ title: "loud", album: "A", artist: "Ana", loud: -10, albumLoud: -12, peak: -0.1 }, { title: "quiet", album: "A", artist: "Ana", loud: -30, peak: -9 }, { title: "not heard yet", artist: "Ana" }],
    { loudness: -18 },
  );
  const decibels = (row, together) => Math.round(200 * Math.log10(some.gain(row, together))) / 10;
  assert.deepEqual([decibels(0), decibels(1), decibels(2)], [-8, 8, 0]); // the second is not turned up until it would be cut
  assert.deepEqual([decibels(0, true), decibels(1, true)], [-6, -6]);
});

test("times, days and numbers as people write them", () => {
  assert.deepEqual([0, 7.9, 187, 3765].map(qaudio.time), ["0:00", "0:07", "3:07", "1:02:45"]);
  assert.deepEqual([20, 2880, 11520, 400000].map(qaudio.long), ["less than a minute", "48 min", "3 h 12 min", "4.6 days"]);
  assert.deepEqual([19420617, 19420600, 19420000, 0].map(qaudio.day), ["17 June 1942", "June 1942", "1942", ""]);
  assert.equal(qaudio.count(1, ["song", "songs"]), "1 song");
  assert.equal(qaudio.count(1200, ["song", "songs"]), "1,200 songs");
});
