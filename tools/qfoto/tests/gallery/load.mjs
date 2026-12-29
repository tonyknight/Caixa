// The gallery's scripts without a browser, and small libraries to try them on.
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

process.env.QFOTO_MAP_SERVER = "http://127.0.0.1:1"; // no test downloads real maps
export const HERE = dirname(fileURLToPath(import.meta.url));
export const QFOTO = join(HERE, "..", "..");
const require = createRequire(import.meta.url);

export function load(...names) {
  for (const name of names) require(join(QFOTO, "src/qfoto/gallery", `${name}.js`));
  return globalThis.qfoto;
}

export const PYTHON = process.env.QFOTO_PYTHON || "python3";

/** Run one of qfoto's Python scripts, and stop at once if it fails. */
export function python(...words) {
  const ran = spawnSync(PYTHON, words, { encoding: "utf8", cwd: QFOTO });
  if (ran.status !== 0) throw new Error(ran.stderr || String(ran.error));
  return ran.stdout;
}

/** The pieces of a library's index, as the page receives them. */
export function pieces(folder) {
  const read = (name) => JSON.parse(`[${readFileSync(join(folder, ".qfoto/gallery/data", name), "utf8").replace(/^qfoto\.\w+\(/, "").replace(/\);\n$/, "")}]`);
  const [manifest] = read("manifest.js");
  return { manifest, pieces: manifest.pieces.map(([number]) => read(`photos-${number}.js`)[1]) };
}

/** A store of photos given as `{ name, date, people: [...], tags: [...], place, camera, … }`. */
export function storeOf(photos) {
  const qfoto = load("core", "store");
  const store = new qfoto.Store(photos.length);
  const piece = { n: photos.length, ids: [], name: [], folders: [], folder: [], date: [], shape: [], places: [], place: [],
    cameras: [], camera: [], events: [], event: [], text: "", mark: "", videos: [], live: [], long: [], at: [], names: [], people: [], who: [],
    paths: [], tags: [], tag: [] };
  const text = [];
  const put = (list, value) => (value === undefined || value === null ? -1 : list.push(value) - 1);
  photos.forEach((photo, row) => {
    piece.ids.push([photo.id ?? row + 1, 1]);
    piece.name.push(photo.name ?? `${row}.jpg`);
    piece.folder.push(put(piece.folders, photo.folder ?? ""));
    piece.date.push(photo.date ?? 0);
    piece.shape.push(1000 * (photo.shape ?? 1.5));
    piece.place.push(put(piece.places, photo.place));
    piece.camera.push(put(piece.cameras, photo.camera));
    piece.event.push(put(piece.events, photo.event));
    text.push(qfoto.words(photo.text ?? "") + (photo.other ? `|${qfoto.words(photo.other)}` : ""));
    piece.mark += photo.mark ?? String(row + 1).padStart(16, "0");
    if (photo.video) piece.videos.push(row);
    if (photo.live) piece.live.push(row);
    if (photo.long) piece.long.push(row, photo.long);
    if (photo.at) piece.at.push(row, Math.round(photo.at[0] * 1e5), Math.round(photo.at[1] * 1e5));
    piece.people.push((photo.people ?? []).length);
    for (const name of photo.people ?? []) piece.who.push(put(piece.names, name));
    piece.tags.push((photo.tags ?? []).length);
    for (const path of photo.tags ?? []) piece.tag.push(put(piece.paths, path));
  });
  piece.text = text.join("\n");
  store.add(piece);
  return store.finish();
}
