// Smart albums and albums: which photos they have, and what is counted when.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qfoto = load("core", "query", "store", "search", "tree", "suggest", "albums");

const LIST = [
  { kind: "smart", id: 1, name: "Beaches", query: "beach" },
  { kind: "smart", id: 2, name: "Not to be read", query: "date:never" },
  { kind: "folder", id: 1, name: "Trips", holds: [
    { kind: "album", id: 2, name: "Summer", photos: [40, 10, 77] },
    { kind: "smart", id: 3, name: "Lisbon at sea", query: 'place:Lisbon "the sea" -date:2020' },
    { kind: "folder", id: 5, name: "Far/away", holds: [{ kind: "album", id: 6, name: "Peru", photos: [20] }] },
  ] },
  { kind: "album", id: 3, name: "Summer", photos: [20] },
  { kind: "album", id: 4, name: "São João", photos: [] },
  { kind: "folder", id: 7, name: "Empty", holds: [] },
];

function made(list = LIST) {
  const store = storeOf([
    { id: 10, text: "A beach by the sea", place: ["Portugal", "", "Lisbon", ""], date: 20190101000000 },
    { id: 20, text: "Beaches", date: 20200101000000 },
    { id: 30, text: "The sea", place: ["Portugal", "", "Lisbon", ""], date: 20200501000000 },
    { id: 40, text: "The sea", place: ["Portugal", "", "Lisbon", ""] },
  ]);
  const search = new qfoto.Search(store);
  const trees = new qfoto.Trees(store);
  const albums = new qfoto.Albums(store, search, (parts) => qfoto.query.write(parts));
  albums.set(list, "one");
  const suggestions = new qfoto.Suggestions(search, trees);
  suggestions.albums = albums;
  const find = (q) => [...search.find(qfoto.query.parse(q))].map((row) => store.id[row]).sort();
  return { store, search, albums, suggestions, find };
}

test("an album finds its photos, by its name, its folder, or both", () => {
  const { find, albums } = made();
  assert.deepEqual(find("album:Summer"), [10, 20, 40]); // there are two of that name
  assert.deepEqual(find("album:trips/summer"), [10, 40]); // 77 is not here
  assert.deepEqual(find("album:/Summer"), [20]);
  assert.deepEqual(find("album:Trips"), [10, 20, 40]);
  assert.deepEqual(find('album:"Far\\/away"'), [20]);
  assert.deepEqual(find('album:"sao joao"'), []);
  assert.deepEqual(find("-album:Trips"), [30]);
  assert.deepEqual(find("album:Nothing"), []);
  // Each is written so that it finds its own photos only.
  const own = Object.fromEntries(albums.albums().map(({ id, path }) => [id, qfoto.query.writePart(albums.part(path))]));
  assert.deepEqual(own, { 2: "album:Trips/Summer", 6: "album:Peru", 3: "album:/Summer", 4: 'album:"São João"' });
  assert.deepEqual(albums.of(1).map(({ name }) => name), ["Peru", "Summer"]);
});

test("what an album holds is found anew when it changes", () => {
  const { find, albums } = made();
  assert.deepEqual(find("album:Peru"), [20]);
  albums.set([{ kind: "album", id: 6, name: "Peru", photos: [30, 40] }], "two");
  assert.deepEqual(find("album:Peru"), [30, 40]);
  assert.deepEqual(find("album:Summer"), []);
});

test("a smart album's photos are counted in the background, and as they are found", async () => {
  const { albums, search } = made();
  assert.equal(albums.counts.size, 0);
  while (albums.counts.size < 3) await new Promise((done) => setTimeout(done, 5));
  assert.deepEqual([...albums.counts], [["beach", 2], ["date:never", null], ['place:Lisbon "the sea" -date:2020', 2]]);
  assert.equal(search.kept.size, 0); // what someone looks at is not pushed out by it
  for (const q of ["", "beach sea", "-beach", "place:Portugal,Spain -date:2019", "20190101", "1.jpg", "album:Trips"]) {
    const parts = qfoto.query.parse(q);
    const steps = search.counting(parts);
    let step;
    do step = steps.next();
    while (!step.done);
    assert.equal(step.value, search.find(parts).length, q);
  }
});

test("albums are suggested, each with its folder", () => {
  const { suggestions } = made();
  const found = suggestions.for("album:su", 8);
  assert.deepEqual(found.map(({ text, about, count, insert }) => [text, about, count, insert]), [["Summer", "Trips", 2, "Trips/Summer "], ["Summer", undefined, 1, "/Summer "]]);
});
