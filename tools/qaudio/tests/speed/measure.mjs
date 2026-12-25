// How fast the page is with a very large vault, on a fast computer and on one six times slower.
//
//   node tests/speed/measure.mjs <vault> [--json] [--once]
//
// Make the vault first: python tests/large_vault.py <folder>
// It fails when a target of the Requirements (R4) is missed. The numbers are the middle of three tries,
// or, with --once, those of one.
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { pathToFileURL } from "node:url";
import { browserOf } from "../browser/open.mjs";

const TARGETS = {
  "First artists on the screen": [1000, 3000],
  "Everything read": null, // told, without a target
  "The list after a change of the query": [100, 300],
  "The same, the longest of eight": null, // the first word, when it is typed before all is ready
  "What is suggested after a key": [100, 300],
  "The songs in another order": [100, 300],
  "The same by title, the first time": null,
  "The genres, and the decades": [100, 300],
  "A choice in the three columns": [100, 300],
  "An artist's page": [100, 300],
  "An album's page": [100, 300],
  "The sound after a click on a song": [200, 500],
  "Longest pause while scrolling songs": [50, 150],
  "Longest pause while scrolling albums": [50, 150],
  "Silence between two songs": [5, 20],
};
const [folder] = process.argv.slice(2).filter((word) => !word.startsWith("--"));
const browser = await browserOf();

/** Runs in the page before anything else: notes when the first screen of artists has been drawn. */
function watch() {
  const look = () => {
    const seen = [...document.querySelectorAll(".tile img")].filter((one) => one.getBoundingClientRect().top < innerHeight);
    if (seen.length > 5 && seen.every((one) => one.complete && one.naturalWidth)) window.firstArtists = performance.now();
    else requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
  window.addEventListener("qaudio ready", () => (window.allRead = performance.now()));
}

/** Goes to addresses as a click does, and says how long each took until it was drawn. */
async function go(addresses) {
  const took = [];
  for (const address of addresses) {
    const from = performance.now();
    const drawn = new Promise((done) => window.addEventListener("hashchange", () => requestAnimationFrame(() => setTimeout(() => done(performance.now()))), { once: true }));
    location.hash = address;
    took.push((await drawn) - from);
    await new Promise((done) => setTimeout(done, 60));
  }
  return took;
}

/** Types into the search box, and says how long each key took until its suggestions were drawn. */
async function type(text) {
  const input = document.querySelector(".search input");
  input.focus();
  const took = [];
  for (let k = 1; k <= text.length; k++) {
    const from = performance.now();
    input.value = text.slice(0, k);
    input.setSelectionRange(k, k);
    input.dispatchEvent(new Event("input"));
    await new Promise((done) => requestAnimationFrame(() => setTimeout(done)));
    took.push(performance.now() - from);
  }
  input.value = "";
  input.blur();
  return Math.max(...took);
}

/** Scrolls the page steadily, about 3,600 pixels a second, and says how long the longest frame took. */
async function scroll() {
  const middle = document.querySelector(".middle");
  middle.scrollTop = middle.scrollHeight * 0.4;
  await new Promise((done) => setTimeout(done, 400));
  let longest = 0;
  let last = await new Promise(requestAnimationFrame);
  for (let k = 0; k < 150; k++) {
    middle.scrollTop += 60;
    const now = await new Promise(requestAnimationFrame);
    longest = Math.max(longest, now - last);
    last = now;
  }
  return longest;
}

/** Plays songs far apart, and says how long it took until they were heard: the middle of five. */
async function sound() {
  const { page } = qaudio;
  const took = [];
  for (const part of [0.1, 0.7, 0.35, 0.9, 0.5]) {
    const from = performance.now();
    page.play(page.store, page.store.order, Math.floor(part * page.store.count));
    const { audio } = page.player;
    await new Promise((done) => audio.addEventListener("playing", done, { once: true }));
    took.push(performance.now() - from);
    await new Promise((done) => setTimeout(done, 100));
  }
  page.player.pause();
  return took.sort((a, b) => a - b)[2];
}

const middleOf = (values) => [...values].sort((a, b) => a - b)[values.length >> 1];

async function visit(slow) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();
  page.setDefaultTimeout(30000);
  await page.addInitScript(watch);
  if (slow > 1) await (await context.newCDPSession(page)).send("Emulation.setCPUThrottlingRate", { rate: slow });
  return page;
}

async function once(slow) {
  const page = await visit(slow);
  await page.goto(pathToFileURL(join(folder, "index.html")).href, { waitUntil: "commit" });
  await page.waitForFunction(() => window.firstArtists && window.allRead);
  const said = await page.evaluate(() => ({ first: window.firstArtists, all: window.allRead }));
  const queries = ["ember", "year:1970..1979", "ember year:1970..1979", "paper lan", "genre:folk -ember", "length:..3:00 silver", "missing:cover", "artist:ada"];
  const lists = await page.evaluate(go, queries.map((q) => `#q=${q}`));
  const [artists, albums] = await page.evaluate(() => {
    const { store } = qaudio.page;
    const some = [...store.names.albums.keys()].sort((a, b) => store.names.songs[b] - store.names.songs[a]);
    return [[0, 10, 1000].map((k) => `#artist=${store.names.name[some[k]]}`), [5, 5000, 9000].map((k) => qaudio.page.albumAddress(store, k))];
  });
  const result = {
    "First artists on the screen": said.first,
    "Everything read": said.all,
    "The list after a change of the query": middleOf(lists),
    "The same, the longest of eight": Math.max(...lists),
    "An artist's page": Math.max(...(await page.evaluate(go, artists))),
    "An album's page": Math.max(...(await page.evaluate(go, albums))),
  };
  await page.evaluate(go, ["#view=songs"]);
  result["What is suggested after a key"] = Math.max(await page.evaluate(type, "ember lan"), await page.evaluate(type, "genre:ja"));
  [result["The same by title, the first time"]] = await page.evaluate(go, ["#view=songs&sort=title"]);
  result["The songs in another order"] = Math.max(...(await page.evaluate(go, ["#view=songs&sort=-year", "#view=songs&sort=album", "#view=songs&sort=-title"])));
  result["The genres, and the decades"] = Math.max(...(await page.evaluate(go, ["#view=genres", "#view=decades"])));
  await page.evaluate(go, ["#view=songs"]);
  await page.evaluate(() => qaudio.page.toggleColumns());
  result["A choice in the three columns"] = Math.max(...(await page.evaluate(go, ["#view=songs&q=genre:Jazz", "#view=songs&q=genre:Folk,Jazz", "#view=songs&q=year:1975"])));
  await page.evaluate(() => qaudio.page.toggleColumns());
  await page.mouse.click(700, 500); // (browsers want one before there is sound)
  result["The sound after a click on a song"] = await page.evaluate(sound);
  await page.evaluate(go, ["#view=songs"]);
  result["Longest pause while scrolling songs"] = await page.evaluate(scroll);
  await page.evaluate(go, ["#view=albums"]);
  result["Longest pause while scrolling albums"] = await page.evaluate(scroll);
  await page.context().close();
  return result;
}

/** A tone of three quarters of a second, as a WAV file. */
function tone(hertz) {
  const [rate, count] = [44100, 33075];
  const file = Buffer.alloc(44 + 2 * count);
  file.write("RIFF", 0), file.writeUInt32LE(36 + 2 * count, 4), file.write("WAVEfmt ", 8), file.writeUInt32LE(16, 16);
  file.writeUInt16LE(1, 20), file.writeUInt16LE(1, 22), file.writeUInt32LE(rate, 24), file.writeUInt32LE(2 * rate, 28);
  file.writeUInt16LE(2, 32), file.writeUInt16LE(16, 34), file.write("data", 36), file.writeUInt32LE(2 * count, 40);
  for (let k = 0; k < count; k++) file.writeInt16LE(Math.round(16000 * Math.sin((2 * Math.PI * hertz * k) / rate)), 44 + 2 * k);
  return file;
}

/** Listens to two tones played one after the other, and says how many milliseconds between them were
 * silent. A page from a folder may not listen to what it plays, so here it is served. */
async function silence(slow) {
  const page = await visit(slow);
  const types = { ".js": "text/javascript", ".css": "text/css", ".html": "text/html", ".jpg": "image/jpeg" };
  await page.route("http://localhost/**", (route) => {
    const path = decodeURIComponent(new URL(route.request().url()).pathname).slice(1);
    const heard = /^tone(\d+)\.wav$/.exec(path);
    if (heard) return route.fulfill({ body: tone(Number(heard[1])), contentType: "audio/wav" });
    const file = join(folder, path);
    if (!existsSync(file)) return route.fulfill({ status: 404 });
    return route.fulfill({ body: readFileSync(file), contentType: types[extname(file)] ?? "application/octet-stream" });
  });
  await page.goto("http://localhost/index.html");
  await page.waitForFunction(() => window.allRead);
  await page.mouse.click(700, 400);
  const quiet = await page.evaluate(async () => {
    const context = new AudioContext({ sampleRate: 44100 });
    const code = `registerProcessor("ear", class extends AudioWorkletProcessor {
      process([[channel]]) { if (channel) this.port.postMessage(channel.slice()); return true; } });`;
    await context.audioWorklet.addModule(URL.createObjectURL(new Blob([code], { type: "text/javascript" })));
    const ear = new AudioWorkletNode(context, "ear");
    const heard = [];
    ear.port.onmessage = ({ data }) => heard.push(data);
    const all = context.createGain();
    all.connect(ear);
    let left = [440, 550].map((hertz) => ({ src: `tone${hertz}.wav`, length: 0.75, gain: 1 }));
    const done = new Promise((resolve) => {
      const player = new qaudio.Player({ next: () => left[0], went: () => left.shift(), ended: resolve, failed: resolve, changed: () => {} });
      for (const audio of player.pair) context.createMediaElementSource(audio).connect(all);
      player.play(left.shift());
    });
    await done;
    await new Promise((later) => setTimeout(later, 300));
    const sound = heard.flatMap((part) => [...part]);
    const loud = (value) => Math.abs(value) > 0.02;
    const [first, last] = [sound.findIndex(loud), sound.findLastIndex(loud)];
    let [longest, run] = [0, 0];
    for (let k = first; k <= last; k++) longest = Math.max(longest, (run = loud(sound[k]) ? 0 : run + 1));
    return { longest: (longest / 44100) * 1000, seconds: (last - first) / 44100 };
  });
  await page.context().close();
  if (quiet.seconds < 1.4 || quiet.seconds > 1.6) throw new Error(`a second and a half of sound were heard as ${quiet.seconds}`);
  return quiet.longest;
}

const results = {};
for (const slow of [1, 6]) {
  const tries = [];
  for (let k = 0; k < (process.argv.includes("--once") ? 1 : 3); k++) tries.push(await once(slow));
  const silences = await Promise.all(tries.map(() => silence(slow))); // (at once: they mostly wait)
  tries.forEach((one, k) => (one["Silence between two songs"] = silences[k]));
  for (const name of Object.keys(TARGETS)) (results[name] ??= []).push(middleOf(tries.map((one) => one[name])));
}
await browser.close();

if (process.argv.includes("--json")) console.log(JSON.stringify(results));
let missed = 0;
for (const [name, [fast, slow]] of Object.entries(results)) {
  const target = TARGETS[name];
  const late = target && (fast > target[0] || slow > target[1]);
  missed += late ? 1 : 0;
  const ms = (value) => `${value < 10 ? value.toFixed(1) : Math.round(value)} ms`.padStart(9);
  console.log(`${name.padEnd(40)} ${ms(fast)} ${ms(slow)}   ${target ? `of ${target.join(" and ")}${late ? "   MISSED" : ""}` : ""}`);
}
process.exitCode = missed ? 1 : 0;
