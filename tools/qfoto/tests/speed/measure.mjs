// How fast the gallery is with a very large library, on a fast computer and on one six times slower.
//
//   node tests/speed/measure.mjs <Master Folder> [--json]
//
// Make the library first: python tests/big_library.py <Master Folder>
// It fails when a target of the Requirements (R4) is missed. The numbers are the middle of three tries.
import { browserOf, visit } from "../browser/open.mjs";

const TARGETS = {
  "First photos on the screen": [1000, 3000],
  "Longest pause while scrolling": [50, 150],
  "Longest pause in flicks of 50,000 pixels/s": null, // told, without a target
  "A full screen of photos after a jump": [300, 900],
  "The photos after a change of the query": [100, 300],
  "The same, the longest of seven": null, // the first word, when it is typed before all is ready
  "The left panel's counts after it": null,
  "Longest pause while smart albums are counted": [50, 150],
  "All thirty of them counted, at rest": null,
  "The next photo, from its neighbour": [100, 300],
  "The map of all the photos, opened": null,
  "Longest pause while the map moves": [50, 150],
  "Longest pause while the map comes closer": [50, 150],
};
const [folder] = process.argv.slice(2).filter((word) => !word.startsWith("--"));
const browser = await browserOf();

/** Runs in the page before anything else: notes when the first screen of photos has been drawn. */
function watch() {
  const look = () => {
    const seen = [...document.querySelectorAll(".photo")].filter((p) => p.getBoundingClientRect().top < innerHeight);
    if (seen.length > 5 && seen.every((p) => p.classList.contains("here"))) window.firstPhotos = performance.now();
    else requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
}

/** Scrolls by `step(k)` for `frames` frames, and says how long the longest took. */
async function scroll([kind, frames]) {
  const s = document.querySelector(".grid");
  const steps = {
    steady: () => (s.scrollTop += 60), // about 3,600 pixels a second
    race: (k) => (s.scrollTop += k % 50 < 25 ? 900 : 150), // flicks of 50,000 pixels a second
  };
  s.scrollTop = s.scrollHeight * 0.2;
  await new Promise((done) => setTimeout(done, 400));
  let longest = 0;
  let last = await new Promise(requestAnimationFrame);
  for (let k = 0; k < frames; k++) {
    steps[kind](k);
    const now = await new Promise(requestAnimationFrame);
    longest = Math.max(longest, now - last);
    last = now;
  }
  return longest;
}

/** Jumps to places far apart, and says how long the screen took to fill: the middle of five. */
async function jump() {
  const s = document.querySelector(".grid");
  const took = [];
  for (const part of [0.83, 0.31, 0.62, 0.12, 0.47]) {
    const from = performance.now();
    s.scrollTop = part * s.scrollHeight;
    for (let full = false; !full; ) {
      if (performance.now() > from + 10000) throw new Error("the screen never filled");
      await new Promise(requestAnimationFrame);
      const seen = [...document.querySelectorAll(".photo")].filter((p) => {
        const box = p.getBoundingClientRect();
        return box.bottom > 60 && box.top < innerHeight;
      });
      full = seen.length > 5 && performance.now() > from + 40 && seen.every((p) => p.classList.contains("here"));
    }
    took.push(performance.now() - from);
  }
  return took.sort((a, b) => a - b)[2];
}

/** Changes the query as a click or a key does, and says how long the photos took to change, and then
 * the panel's counts: seven queries, each asked for the first time. */
async function change() {
  const { gallery } = qfoto;
  const queries = ["beach", "date:2010..2015", 'person:"Ana Silva"', "tag:Places wedding", "", "place:Portugal -kind:video snow", "missing:caption"];
  const [photos, counts] = [[], []];
  for (const q of queries) {
    const from = performance.now();
    // Right after the next frame has been drawn, before anything the page itself does then.
    const drawn = new Promise((done) => requestAnimationFrame(() => setTimeout(() => done(performance.now()))));
    gallery.go({ q });
    photos.push((await drawn) - from);
    while (gallery.panel.parts !== gallery.parts) await new Promise(requestAnimationFrame);
    counts.push(performance.now() - from);
    await new Promise((done) => setTimeout(done, 300));
  }
  return [photos, counts];
}

/** Scrolls while the smart albums are counted, for 200 frames, and says how long the longest took;
 * then lets them be counted again in peace, and says how long that took. */
async function count() {
  const { albums } = qfoto.gallery;
  const again = () => (albums.counts.clear(), albums.count());
  const s = document.querySelector(".grid");
  s.scrollTop = s.scrollHeight * 0.4;
  let longest = 0;
  let last = await new Promise(requestAnimationFrame);
  for (let k = 0; k < 200; k++) {
    if (k === 0 || albums.counts.size === 30) again();
    s.scrollTop += 60;
    const now = await new Promise(requestAnimationFrame);
    longest = Math.max(longest, now - last);
    last = now;
  }
  const from = performance.now();
  again();
  while (albums.counts.size < 30) await new Promise((done) => setTimeout(done, 20));
  return [longest, performance.now() - from];
}

/** Goes from one photo to the next, and says how long until it is on the screen: the middle of nine.
 * (The files themselves are not in a made-up library: what is measured is the large thumbnail.) */
async function next() {
  const { gallery } = qfoto;
  const { detail, grid } = gallery;
  gallery.open(grid.rows.find((row, k) => k > 40 && ![0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10].some((n) => gallery.store.video[grid.rows[k + n]])));
  const took = [];
  for (let k = 0; k < 9; k++) {
    await new Promise((done) => setTimeout(done, 700)); // a look at it
    const from = performance.now();
    detail.step(1);
    while (!(detail.shows.complete && detail.shows.naturalWidth)) await new Promise(requestAnimationFrame);
    await new Promise((done) => requestAnimationFrame(() => setTimeout(done)));
    took.push(performance.now() - from);
  }
  return took;
}

/** Opens the map of all the photos, moves it and brings it closer: how long until it was drawn, and the
 * longest pauses. */
async function map() {
  const { gallery } = qfoto;
  const from = performance.now();
  gallery.go({ view: "map", photo: "" });
  const { map } = gallery;
  while (map.frame || !map.chart.done || !map.chart.world.names) await new Promise((done) => setTimeout(done, 10));
  const opened = performance.now() - from;
  const pause = async (frames, step) => {
    let longest = 0;
    let last = await new Promise(requestAnimationFrame);
    for (let k = 0; k < frames; k++) {
      step(k);
      const now = await new Promise(requestAnimationFrame);
      longest = Math.max(longest, now - last);
      last = now;
    }
    return longest;
  };
  map.look({ x: 0.47, y: 0.38, zoom: 5.4 });
  await new Promise((done) => setTimeout(done, 1500));
  const moved = await pause(150, () => map.pan(12, 5, false));
  map.look({ x: 0.474, y: 0.383, zoom: 3 });
  await new Promise((done) => setTimeout(done, 1500));
  const closer = await pause(150, () => map.closer(0.04, undefined, undefined, false));
  return [opened, moved, closer];
}

async function once(slow) {
  const page = await visit(browser, folder, { slow, before: watch });
  await page.waitForFunction(() => window.firstPhotos, null, { polling: 50 });
  const took = { "First photos on the screen": await page.evaluate(() => window.firstPhotos) };
  took["Longest pause while scrolling"] = await page.evaluate(scroll, ["steady", 200]);
  took["Longest pause in flicks of 50,000 pixels/s"] = await page.evaluate(scroll, ["race", 200]);
  took["A full screen of photos after a jump"] = await page.evaluate(jump);
  const [photos, counts] = await page.evaluate(change);
  took["The photos after a change of the query"] = middle(photos);
  took["The same, the longest of seven"] = Math.max(...photos);
  took["The left panel's counts after it"] = middle(counts);
  await page.evaluate(() => qfoto.gallery.go({ q: "" }));
  await page.waitForTimeout(1000);
  [took["Longest pause while smart albums are counted"], took["All thirty of them counted, at rest"]] = await page.evaluate(count);
  took["The next photo, from its neighbour"] = middle(await page.evaluate(next));
  [took["The map of all the photos, opened"], took["Longest pause while the map moves"], took["Longest pause while the map comes closer"]] = await page.evaluate(map);
  await page.context().close();
  return took;
}

const middle = (values) => values.toSorted((a, b) => a - b)[values.length >> 1];
const found = {};
for (const [column, slow] of [[0, 1], [1, 6]]) {
  const tries = [];
  for (let k = 0; k < 3; k++) tries.push(await once(slow));
  for (const name of Object.keys(tries[0])) (found[name] ??= [])[column] = Math.round(middle(tries.map((t) => t[name])));
}
await browser.close();

if (process.argv.includes("--json")) console.log(JSON.stringify(found));
else {
  console.log(`${"milliseconds".padEnd(46)}fast (target)      slowed 6 times (target)`);
  for (const [name, [fast, slowed]] of Object.entries(found)) {
    const [a, b] = TARGETS[name] ?? ["none", "none"];
    console.log(`${name.padEnd(46)}${`${fast} (${a})`.padEnd(19)}${slowed} (${b})`);
  }
}
const missed = Object.entries(found).filter(([name, took]) => took.some((t, k) => t > (TARGETS[name]?.[k] ?? Infinity)));
for (const [name] of missed) console.error(`Missed: ${name}`);
process.exitCode = missed.length ? 1 : 0;
