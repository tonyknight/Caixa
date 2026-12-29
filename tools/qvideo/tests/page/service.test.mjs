// What the page tells the service, and what it does while the service is away.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qvideo = load("core", "lists", "service");
const kept = new Map();
qvideo.remember = (name, value) => (value === undefined ? kept.get(name) : void kept.set(name, value));
const settle = () => new Promise((done) => setTimeout(done, 5));

/** A store of four videos with its service, and what the vault was sent. `answers`: one for each time; `null`: the service is away. */
function served(...answers) {
  kept.clear();
  const store = storeOf([
    { title: "Rain", people: "Ana", tags: ["Boat"], date: 20040704 },
    { title: "Harbour", people: "Ana", tags: ["Anny"], date: 20050704 },
    { title: "Salt", subjects: "Lake", tags: ["Anny", "Boat"], date: 20060704 },
    { title: "Rope", people: ["Rui", "Ana"], tags: "Anny", date: 20070704 },
  ], { vault: "one" });
  store.base = "";
  const [sent, told] = [[], []];
  const send = async (address, body) => {
    sent.push(JSON.parse(body));
    const answer = answers.length ? answers.shift() : {};
    if (answer === null) throw new TypeError("away");
    return { ok: !answer.wrong, status: answer.wrong ? 503 : 200, json: async () => ({ refused: [], mark: "m", ...answer }) };
  };
  store.lists = new qvideo.Lists(store, [], [], () => {});
  store.service = new qvideo.Service(store, (text) => told.push(text), send);
  return { store, sent, told, service: store.service };
}
const kindOf = (store, name) => store.tags.kind[store.tagNamed(name)];
const videosOf = (store, name) => [...store.withTag.of(store.tagNamed(name))].map((row) => store.title(row)).sort();

test("plays, stars, places and answers are sent once, together", async () => {
  const { store, sent, service } = served();
  const [one, two] = [store.mark(0), store.mark(1)];
  service.played(one);
  service.stars([one, two], 4);
  service.place(two, 700);
  service.tag("Boat", "subjects", null);
  await service.send();
  await settle();
  assert.equal(sent.length, 1);
  const [{ plays, stars, places, tags }] = sent;
  assert.deepEqual([plays.map(([mark]) => mark), stars[one][1], stars[two][1], places[two][1], tags], [[one], 4, 4, 700, [["Boat", "subjects", null]]]);
  assert.equal(service.waits, false);
});

test("what could not be sent is remembered by the browser, and shown when one comes back", async () => {
  const { store, service, told } = served(null, null);
  service.stars([store.mark(2)], 5);
  service.place(store.mark(2), 700);
  service.tag("Boat", "people", null);
  service.tag("Anny", "people", "Ana");
  await service.send();
  assert.deepEqual([service.waits, told], [true, []]); // (once is nothing)
  await service.send();
  clearTimeout(service.timer);
  assert.match(told.join(), /qvideo serve does not answer/);
  const remembered = new Map(kept);
  const again = served();
  for (const [name, value] of remembered) kept.set(name, value);
  const service2 = (again.store.service = new qvideo.Service(again.store, () => {}, async () => ({ ok: true, json: async () => ({ refused: [], mark: "m" }) })));
  service2.remind();
  assert.deepEqual([again.store.stars[2], again.store.place[2], kindOf(again.store, "Boat")], [5, 700, qvideo.PERSON]);
  assert.equal(again.store.tagNamed("Anny"), again.store.tagNamed("Ana"));
});

test("an answer: a person, something else, the same as another, or no tag", () => {
  const { store } = served();
  assert.deepEqual([kindOf(store, "Boat"), kindOf(store, "Anny")], [qvideo.NOT_SAID, qvideo.NOT_SAID]);
  store.answered(store.tagNamed("Boat"), "subjects");
  assert.equal(kindOf(store, "Boat"), qvideo.SUBJECT);
  store.answered(store.tagNamed("Anny"), "people", store.tagNamed("Ana"));
  assert.deepEqual(videosOf(store, "Ana"), ["Harbour", "Rain", "Rope", "Salt"]); // each once
  assert.equal(store.tagged.of(3).length, 2);
  assert.deepEqual(store.tags.others.get(store.tagNamed("Ana")), ["Anny"]);
  store.answered(store.tagNamed("Boat"), "none");
  assert.equal(store.tagNamed("Boat"), -1);
  assert.deepEqual([0, 1, 2, 3].map((row) => store.tagged.of(row).length), [1, 1, 2, 2]);
  assert.equal(store.unanswered().length, 0);
});

test("the same as one of whom nobody has said it yet: both are what is said now", () => {
  const { store } = served();
  store.answered(store.tagNamed("Boat"), "people", store.tagNamed("Anny"));
  assert.equal(kindOf(store, "Boat"), qvideo.PERSON);
  assert.deepEqual(videosOf(store, "Anny"), ["Harbour", "Rain", "Rope", "Salt"]);
});
