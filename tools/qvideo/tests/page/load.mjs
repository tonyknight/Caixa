// The page's scripts without a browser, and small vaults to try them on.
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

export const HERE = dirname(fileURLToPath(import.meta.url));
export const QVIDEO = join(HERE, "..", "..");
const require = createRequire(import.meta.url);

export function load(...names) {
  for (const name of names) require(join(QVIDEO, "src/qvideo/page", `${name}.js`));
  return globalThis.qvideo;
}

export const PYTHON = process.env.QVIDEO_PYTHON || "python3";

/** Run one of qvideo's Python scripts, and stop at once if it fails. */
export function python(...words) {
  const ran = spawnSync(PYTHON, words, { encoding: "utf8", cwd: QVIDEO });
  if (ran.status !== 0) throw new Error(ran.stderr || String(ran.error));
  return ran.stdout;
}

/** A vault's data files, as the page receives them. */
export function reader(folder) {
  return (name) => JSON.parse(readFileSync(join(folder, ".qvideo/page/data", `${name}.js`), "utf8").replace(/^qvideo\.take\(/, "").replace(/\);\n$/, ""));
}

/** A store of videos given as `{ title, artist, guests, date, time, people, subjects, tags, genres, length, note, … }`, `date`
 * as 20040704 or a year alone; `more`: what the manifest says besides, such as `centre: "day"`; `listening`: a piece of that. */
export function storeOf(videos, more = {}, listening = null) {
  const qvideo = load("core", "store");
  const list = (value) => (value === undefined ? [] : Array.isArray(value) ? value : [value]);
  const [names, tags, kinds] = [[], [], []];
  const id = (all, name) => (all.includes(name) ? all.indexOf(name) : all.push(name) - 1) + 1;
  const plain = (text) => qvideo.words(text.replace(/^The /, ""));
  const rank = (texts) => texts.map((text) => texts.filter((other) => plain(other) < plain(text)).length);
  const piece = { n: videos.length, ids: [1, videos.length], title: [], text: [], file: [], mark: "", plays: "", folder: [], date: [], time: [], length: [], genre: [], type: [], added: [],
    pictures: [], loud: [], peak: [], parts: [], tags: [], who: [], tagged: [], notes: [], types: [], genres: [], days: [], folders: [""] };
  videos.forEach((video, row) => {
    const parts = [...list(video.artist).map((name) => id(names, name) * 2), ...list(video.guests).map((name) => id(names, name) * 2 + 1)];
    const of = [["people", 1], ["subjects", 2], ["tags", 0]].flatMap(([field, kind]) => list(video[field]).map((tag) => ((kinds[id(tags, tag) - 1] = kind), id(tags, tag))));
    piece.who.push(...parts);
    piece.parts.push(parts.length);
    piece.tagged.push(...of);
    piece.tags.push(of.length);
    piece.title.push(video.title ?? "");
    piece.text.push([video.title, video.note, video.caption].filter(Boolean).map((said) => `${qvideo.words(said)} `).join("").trimEnd());
    piece.file.push(video.file ?? `${row}.mp4`);
    piece.mark += video.mark ?? String(row + 1).padStart(16, "0");
    piece.plays += video.browser ?? 2;
    piece.folder.push(0);
    piece.date.push(video.date > 9999 ? video.date : (video.date ?? 0) * 10000);
    piece.time.push(video.time ?? -1);
    piece.length.push(10 * (video.length ?? 180));
    piece.genre.push(piece.genres.push(list(video.genres)) - 1);
    piece.type.push(piece.types.push(video.type ?? "mp4") - 1);
    piece.added.push(piece.days.push(video.added ?? 20260101) - 1);
    piece.pictures.push(video.pictures ?? 0);
    piece.loud.push(10 * (video.loud ?? 0));
    piece.peak.push(10 * (video.peak ?? 0));
    if (video.note) piece.notes.push(row, video.note);
  });
  for (const name of ["title", "text", "file"]) piece[name] = piece[name].join("\n");
  const store = new qvideo.Store({ count: videos.length, centre: "artist", play: { even_volume: true }, loudness: -18, ...more });
  const has = (all, name, fields) => videos.filter((video) => fields.some((field) => list(video[field]).includes(name))).length;
  const of = (all) => ({ ids: all.length ? [1, all.length] : [], rank: rank(all), links: {}, others: {}, stands: {} });
  store.setNames({ ...of(names), name: names.join("\n"), sort: names.map(() => "").join("\n"), pictures: {}, videos: names.map((name) => has(names, name, ["artist"])) });
  store.setTags({ ...of(tags), tag: tags.join("\n"), kind: kinds.join(""), videos: tags.map((tag) => has(tags, tag, ["tags", "people", "subjects"])) });
  store.add(piece);
  if (listening) store.addListening(0, listening);
  return store.finish();
}
