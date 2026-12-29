// How fast the page is with very large vaults, on a fast computer and on one six times slower.
//
//   node tests/speed/measure.mjs <vault> [<vault> …] [--json] [--once]
//
// Make the vaults first: python tests/large_video_vault.py <folder>
// It fails when a target of the Requirements (R3) is missed. The numbers are the middle of three tries,
// or, with --once, those of one.
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { browserOf } from "../browser/open.mjs";

const TARGETS = {
  "First stills on the screen": [1000, 3000],
  "Everything read": null, // told, without a target
  "The list after a change to the query": [100, 300],
  "The same, the longest": null, // the first word, when it is typed before all is ready
  "An artist, a day or a person after a click": [100, 300],
  "A view on the left after a click": [100, 300],
  "The first moving picture after a click": [300, 1000],
  "Longest pause while scrolling all videos": [50, 150],
  "Longest pause while scrolling the largest year": [50, 150],
};
const folders = process.argv.slice(2).filter((word) => !word.startsWith("--"));
const browser = await browserOf();

/** Runs in the page before anything else: notes when every still of the first screen has been drawn. */
function watch() {
  const look = () => {
    const seen = [...document.querySelectorAll(".tile img, .clip img")].filter((one) => one.getBoundingClientRect().top < innerHeight);
    if (seen.length > 2 && seen.every((one) => one.complete && one.naturalWidth)) window.firstStills = performance.now();
    else requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
  window.addEventListener("qvideo ready", () => (window.allRead = performance.now()));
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

/** Plays videos far apart, and says how long it took until a picture was seen: the middle of five. */
async function moving() {
  const { page } = qvideo;
  const took = [];
  for (const part of [0.1, 0.7, 0.35, 0.9, 0.5]) {
    location.hash = "#view=videos";
    await new Promise((done) => setTimeout(done, 300));
    const from = performance.now();
    page.play(page.store, page.store.order, Math.floor(part * page.store.count));
    await new Promise((done) => page.player.film.requestVideoFrameCallback(done));
    await new Promise((done) => page.player.film.requestVideoFrameCallback(done)); // (the second: it moves)
    took.push(performance.now() - from);
  }
  page.player.pause();
  return took.sort((a, b) => a - b)[2];
}

/** What there is much of in a vault: addresses of an artist or two, of days and people, and of the largest year. */
function much() {
  const { store } = qvideo.page;
  const most = ({ videos, name }, field, start = "") => [0, 10, 100].map((k) => [...name.keys()].sort((a, b) => videos[b] - videos[a])[k]).map((one) => `#${field}=${start}${name[one]}`);
  const [year] = store.said.years.filter(([one]) => one).sort((a, b) => b[1] - a[1])[0];
  if (!store.byDay) return { ones: most(store.names, "artist"), year: `#year=${year}` };
  const days = [...store.days.date.keys()].filter((k) => store.days.date[k]).sort((a, b) => store.days.start[b + 1] - store.days.start[b] - store.days.start[a + 1] + store.days.start[a]);
  return { ones: [...days.slice(0, 2).map((k) => `#day=${qvideo.dayAsText(store.days.date[k])}`), ...most(store.tags, "q", "with:").slice(0, 2)], year: `#year=${year}` };
}

const middleOf = (values) => [...values].sort((a, b) => a - b)[values.length >> 1];

async function once(folder, slow) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();
  page.setDefaultTimeout(30000);
  await page.addInitScript(watch);
  if (slow > 1) await (await context.newCDPSession(page)).send("Emulation.setCPUThrottlingRate", { rate: slow });
  await page.goto(pathToFileURL(join(folder, "index.html")).href, { waitUntil: "commit" });
  await page.waitForFunction(() => window.firstStills && window.allRead);
  const said = await page.evaluate(() => ({ first: window.firstStills, all: window.allRead }));
  const lists = await page.evaluate(go, ["ember", "year:1990..2009", "ember year:1990..2009", "ana", "length:..3:00 -ember", "missing:title", "tag:ada", "artist:ada"].map((q) => `#q=${q}`));
  const { ones, year } = await page.evaluate(much);
  const result = {
    "First stills on the screen": said.first,
    "Everything read": said.all,
    "The list after a change to the query": middleOf(lists),
    "The same, the longest": Math.max(...lists),
    "An artist, a day or a person after a click": Math.max(...(await page.evaluate(go, ones))),
    "A view on the left after a click": Math.max(...(await page.evaluate(go, ["#view=videos", "#view=years", "#", year]))),
    "Longest pause while scrolling the largest year": await page.evaluate(scroll),
  };
  await page.evaluate(go, ["#view=videos"]);
  result["Longest pause while scrolling all videos"] = await page.evaluate(scroll);
  await page.mouse.click(700, 5); // (browsers want one before there is sound)
  result["The first moving picture after a click"] = await page.evaluate(moving);
  await context.close();
  return result;
}

const all = {};
let missed = 0;
for (const folder of folders) {
  const results = (all[folder] = {});
  for (const slow of [1, 6]) {
    const tries = [];
    for (let k = 0; k < (process.argv.includes("--once") ? 1 : 3); k++) tries.push(await once(folder, slow));
    for (const name of Object.keys(TARGETS)) (results[name] ??= []).push(middleOf(tries.map((one) => one[name])));
  }
  console.log(folder);
  for (const [name, [fast, slow]] of Object.entries(results)) {
    const target = TARGETS[name];
    const late = target && (fast > target[0] || slow > target[1]);
    missed += late ? 1 : 0;
    const ms = (value) => `${value < 10 ? value.toFixed(1) : Math.round(value)} ms`.padStart(9);
    console.log(`  ${name.padEnd(48)} ${ms(fast)} ${ms(slow)}   ${target ? `of ${target.join(" and ")}${late ? "   MISSED" : ""}` : ""}`);
  }
}
await browser.close();
if (process.argv.includes("--json")) console.log(JSON.stringify(all));
process.exitCode = missed ? 1 : 0;
