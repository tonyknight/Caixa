// Speech: where each episode goes on, what was heard, and which one comes next.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qaudio = load("core", "query", "store", "search", "values", "sort", "speech");
const mark = (row) => String(row + 1).padStart(16, "0");
const WATCH = ["The Last Boat", "Fog", "The Bell", "Cold Water"].map((title, k) => ({ title, show: "The Harbour Watch", date: 19420617 + 7 * k, length: 1800 }));
const NETTLE = [{ title: "Bread", show: "Captain Nettle's Kitchen", date: 19511002, length: 1500 }];

/** A store and its speech; `said`: what the vault knows; `kept`: what the browser does. */
function heard(said = {}, kept = {}) {
  const store = storeOf([...WATCH, ...NETTLE], { centre: "show" }, said);
  const kept_ = { ...kept };
  store.speech = new qaudio.Speech(store, kept, (changes) => Object.assign(kept_, changes));
  return { store, speech: store.speech, kept: kept_ };
}
const zeros = [0, 0, 0, 0, 0];
const at = (values) => zeros.map((_, k) => values[k] ?? 0);

test("an episode goes on where it was left, and begins anew once it was heard", () => {
  const { store, speech, kept } = heard();
  assert.equal(speech.note(1, 4, 1800), false); // hardly begun
  assert.equal(store.place[1], 0);
  assert.deepEqual(kept, {});
  assert.equal(speech.note(1, 700.6, 1800), false);
  assert.equal(store.place[1], 700);
  assert.equal(speech.left(1), "18 min left");
  assert.equal(speech.note(1, 1790, 1800), true); // the last words need nobody
  assert.deepEqual([store.place[1], store.heard[1] > 0, speech.left(1)], [0, true, ""]);
  assert.equal(speech.note(1, 1800, 1800), false); // told once
  assert.equal(speech.note(1, 600, 1800), false); // heard again: its mark stays
  assert.deepEqual([store.place[1], store.heard[1] > 0], [600, true]);
  assert.deepEqual(kept[mark(1)].slice(1), [600, store.heard[1]]);
});

test("the browser remembers it, unless the vault knows something later", () => {
  const { kept, speech } = heard();
  speech.note(0, 900, 1800);
  speech.mark([2, 3], true);
  const again = heard({}, kept).store;
  assert.deepEqual([again.place[0], again.heard[2] > 0, again.heard[3] > 0, again.heard[0]], [900, true, true, 0]);
  const later = qaudio.minutes() + 60;
  const other = heard({ place: at({ 0: 1200 }), left: at({ 0: later }), heard: at({ 1: 5 }) }, kept).store;
  assert.deepEqual([other.place[0], other.heard[1], other.heard[2] > 0], [1200, 5, true]);
  const { store, speech: marks } = heard({ heard: at({ 1: 5 }) }, {});
  marks.mark([1], false);
  assert.equal(store.heard[1], 0);
});

test("which episode to go on with", () => {
  const rows = Uint32Array.of(0, 1, 2, 3);
  const go = (said) => heard(said).speech.goOn(rows);
  assert.equal(go({}), -1);
  assert.equal(go({ heard: at({ 0: 5, 1: 6 }) }), 2); // the one after the last that was heard
  assert.equal(go({ heard: at({ 1: 9, 2: 5 }) }), 3);
  assert.equal(go({ heard: at({ 3: 9, 0: 5 }) }), 1); // the last of all was heard: the first that was not
  assert.equal(go({ heard: at({ 1: 6 }), place: at({ 0: 300, 3: 400 }), left: at({ 0: 8, 3: 7 }) }), 0);
  assert.equal(go({ heard: at({ 1: 9 }), place: at({ 0: 300 }), left: at({ 0: 8 }) }), 2); // left long ago
  assert.equal(go({ heard: at({ 0: 5, 1: 6, 2: 7, 3: 8 }) }), -1);
});

test("the show's next episode, by date", () => {
  const { speech } = heard();
  assert.deepEqual([0, 1, 2, 3, 4].map((row) => speech.next(row)), [1, 2, 3, undefined, undefined]);
});

test("what was begun, in the search and in an order", () => {
  const { store, speech } = heard({ heard: at({ 0: 5 }), place: at({ 2: 300, 4: 60 }), left: at({ 2: 7, 4: 9 }) });
  assert.deepEqual(speech.begun(), [4, 2]);
  const search = new qaudio.Search(store);
  const found = (text) => [...search.find(qaudio.query.parse(text))].sort();
  assert.deepEqual(found("heard:yes"), [0]);
  assert.deepEqual(found("heard:no"), [1, 2, 3, 4]);
  assert.deepEqual([...qaudio.sort.sorted(store, Uint32Array.of(0, 1, 2, 3), "heard")], [2, 1, 3, 0]);
});
