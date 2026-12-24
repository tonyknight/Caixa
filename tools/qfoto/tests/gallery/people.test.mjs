// One person under many names.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load, storeOf } from "./load.mjs";

const qfoto = load("core", "query", "store", "search", "tree", "people", "suggest");

const SAID = {
  back: { name: "Caixa", link: "../index.html" },
  people: [
    { name: "Ana Maria Silva", names: ["Ana", "A. Sílva"], link: "../people/ana.html" },
    { name: "Tomás", names: ["tomas", "Tom"], link: null },
  ],
};
const PHOTOS = [{ people: ["Ana", "Tom"] }, { people: ["A. Silva", "ANA"] }, { people: ["Rosa"] }, { people: ["Tomás"] }, {}];

const made = (said) => {
  const store = storeOf(PHOTOS);
  store.persons = new qfoto.People(said);
  const search = new qfoto.Search(store);
  const trees = new qfoto.Trees(store);
  const find = (text) => [...search.find(qfoto.query.parse(text))].sort();
  return { store, trees, find, suggest: new qfoto.Suggestions(search, trees) };
};
const panel = ({ store, trees }) => {
  const counts = trees.count("person", store.byDate);
  return Object.fromEntries(trees.get("person").nodes.map(({ name }, at) => [name, counts[at]]));
};

test("a person is one entry, and every name finds them", () => {
  const library = made(SAID);
  assert.deepEqual(panel(library), { "Ana Maria Silva": 2, Tomás: 2, Rosa: 1 });
  for (const name of ["ana", '"Ana Maria Silva"', '"A. Silva"']) assert.deepEqual(library.find(`person:${name}`), [0, 1], name);
  assert.deepEqual(library.find("maria"), [0, 1]); // a word of the name to show, which no photo has
  assert.deepEqual(library.find("person:tom"), [0, 3]);
  assert.deepEqual(library.find("person:Rosa"), [2]);
  assert.deepEqual(library.find("missing:person"), [4]);
});

test("without the file everything is as the photos have it", () => {
  for (const said of [undefined, { back: null, people: [] }]) {
    const library = made(said);
    assert.deepEqual(panel(library), { Ana: 2, Tom: 1, "A. Silva": 1, Rosa: 1, Tomás: 1 });
    assert.deepEqual(library.find("person:Ana"), [0, 1]);
    assert.deepEqual(library.find("maria"), []);
    assert.deepEqual(library.store.persons.each(["Ana", "ANA"]).map(({ name }) => name), ["Ana", "ANA"]);
  }
});

test("a person is suggested by any name, and written by the one to show", () => {
  const { suggest } = made(SAID);
  const [first] = suggest.for('person:"a. s', 12);
  assert.deepEqual([first.text, first.about, first.count, first.insert], ["Ana Maria Silva", "Ana, A. Sílva", 2, '"Ana Maria Silva" ']);
  assert.deepEqual(suggest.for("silv", 4).map(({ text }) => text), ["Ana Maria Silva"]);
  assert.equal(suggest.for("person:ros", 10)[0].about, undefined);
});

test("in one photo, a person named twice is one", () => {
  const { store } = made(SAID);
  assert.deepEqual(store.persons.each(["A. Silva", "ANA", "Rosa"]), [
    { name: "Ana Maria Silva", link: "../people/ana.html", written: ["A. Silva", "ANA"] },
    { name: "Rosa", link: undefined, written: ["Rosa"] },
  ]);
});

test("the names stay with a person whose photos say only other names", () => {
  const { find, trees } = made({ people: [{ name: "Rosa Maria", names: ["Rosa"], link: null }] });
  assert.deepEqual(trees.get("person").nodes.map(({ name }) => name), ["Ana", "Tom", "A. Silva", "Rosa Maria", "Tomás"]);
  assert.deepEqual(find('person:"Rosa Maria"'), [2]);
});

test("a link that this page cannot follow is not given", () => {
  assert.equal(qfoto.reach("../people/ana.html"), "../people/ana.html");
  qfoto.served = true;
  assert.equal(qfoto.reach("../people/ana.html"), undefined);
  assert.equal(qfoto.reach("https://example.org/ana"), "https://example.org/ana");
  qfoto.served = false;
  assert.equal(qfoto.reach(null), undefined);
});
