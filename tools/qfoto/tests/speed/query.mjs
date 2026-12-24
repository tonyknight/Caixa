// How long the photos of a query take to find, and the left panel's counts, without a browser.
//
//   node tests/speed/query.mjs <Master Folder>
//
// Every part is worked out anew: nothing is kept from one query to the next.
import { load, pieces } from "../gallery/load.mjs";

const qfoto = load("core", "query", "store", "search", "tree", "suggest");
const time = (name, work) => {
  const took = [];
  let result;
  for (let k = 0; k < 7; k++) {
    const from = performance.now();
    result = work();
    took.push(performance.now() - from);
  }
  took.sort((a, b) => a - b);
  console.log(`${took[3].toFixed(1).padStart(7)} ms  (first or longest ${took[6].toFixed(1)})  ${name}${result === undefined ? "" : `: ${result}`}`);
};

const { manifest, pieces: all } = pieces(process.argv[2]);
const store = new qfoto.Store(manifest.photos);
for (const piece of all) store.add(piece);
store.finish();
const search = new qfoto.Search(store);
const trees = new qfoto.Trees(store);
time("the files' names, one piece", () => ((search.names[0] = null), search.name(0), undefined));
time("the files' names, all", () => (search.names.fill(null), store.starts.forEach((_, piece) => search.name(piece))));
for (const text of ["beach", "a", '"the beach"', "zzz", "wedding dinner -snow", 'person:"Ana Silva"', "person:Ana", "tag:Places", "tag:Places/France", "place:France", "camera:Apple",
  "date:2010..2015", "missing:caption", "missing:person", "kind:video", "area:36,-10,42,-5", 'beach date:2010.. tag:Places place:Portugal -kind:video']) {
  time(text, () => (search.kept.clear(), search.find(qfoto.query.parse(text)).length));
}
for (const field of ["person", "tag", "place", "camera"]) time(`counts of every ${field}`, () => trees.count(field, store.byDate).length);
const suggestions = new qfoto.Suggestions(search, trees);
time("suggestions for “an”, the first time", () => ((suggestions.counts = {}), suggestions.for("an", 2).length));
time("suggestions for “an”", () => suggestions.for("an", 2).length);
