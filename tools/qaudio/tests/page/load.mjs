// The page's scripts without a browser, and small vaults to try them on.
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

export const HERE = dirname(fileURLToPath(import.meta.url));
export const QAUDIO = join(HERE, "..", "..");
const require = createRequire(import.meta.url);

export function load(...names) {
  for (const name of names) require(join(QAUDIO, "src/qaudio/page", `${name}.js`));
  return globalThis.qaudio;
}

export const PYTHON = process.env.QAUDIO_PYTHON || "python3";

/** Run one of qaudio's Python scripts, and stop at once if it fails. */
export function python(...words) {
  const ran = spawnSync(PYTHON, words, { encoding: "utf8", cwd: QAUDIO });
  if (ran.status !== 0) throw new Error(ran.stderr || String(ran.error));
  return ran.stdout;
}

/** A vault's data files, as the page receives them. */
export function reader(folder) {
  return (name) => JSON.parse(readFileSync(join(folder, ".qaudio/page/data", `${name}.js`), "utf8").replace(/^qaudio\.take\(/, "").replace(/\);\n$/, ""));
}

/** A store of songs given as `{ title, artist, guests, album, of, year, track, disc, date, genres, composer, show … }`,
 * with everyone else as `credits: [["Rui Prado", "performer", "trumpet"]]`; `listening`: a piece of that. */
export function storeOf(songs, { stands = {}, ...more } = {}, listening = null) {
  const qaudio = load("core", "store");
  const names = [];
  const albums = [];
  const nameId = (name) => (names.includes(name) ? names.indexOf(name) : names.push(name) - 1) + 1;
  const plain = (text) => qaudio.words(text.replace(/^The /, ""));
  const rank = (texts) => texts.map((text) => texts.filter((other) => plain(other) < plain(text)).length);
  const list = (value) => (value === undefined ? [] : Array.isArray(value) ? value : [value]);
  const piece = { n: songs.length, ids: [1, songs.length], title: [], text: [], file: [], mark: "", album: [], disc: [], track: [], date: [], length: [],
    parts: [], genre: [], kind: [], loud: [], peak: [], added: [], who: [], kinds: [], genres: [], days: [], folders: [], folderOf: [], coverOf: [], playable: [] };
  const others = { parts: [], who: [], detailOf: [], details: [] };
  songs.forEach((song, row) => {
    others.parts.push(song.credits?.length ?? 0);
    for (const [name, role, detail] of song.credits ?? []) {
      if (detail) others.detailOf.push(others.who.length, others.details.push(detail) - 1);
      others.who.push(nameId(name) * 16 + qaudio.OTHERS.indexOf(role));
    }
    const parts = ["artist", "guests", "composer", "show", "station", "host"].flatMap((role, k) => list(song[role]).map((name) => nameId(name) * 8 + k));
    piece.who.push(...parts);
    piece.parts.push(parts.length);
    let album = 0;
    if (song.album) {
      const of = song.of === undefined ? nameId(list(song.artist)[0]) : song.of === null ? 0 : nameId(song.of);
      album = albums.findIndex((one) => one.title === song.album && one.of === of) + 1;
      if (!album) album = albums.push({ title: song.album, of, year: song.year ?? 0, cover: song.cover, kind: song.release, discs: song.discs ?? 1, loud: song.albumLoud ?? 0 });
    }
    piece.album.push(album);
    piece.title.push(song.title);
    piece.text.push(qaudio.words(song.title));
    piece.file.push(`${row}.mp3`);
    piece.mark += song.mark ?? String(row + 1).padStart(16, "0");
    piece.disc.push(song.disc ?? 0);
    piece.track.push(song.track ?? 0);
    piece.date.push(song.date ?? (song.year ?? 0) * 10000);
    piece.length.push(10 * (song.length ?? 180));
    piece.genre.push(piece.genres.push(song.genres ?? []) - 1);
    piece.kind.push(piece.kinds.push(song.kind ?? "mp3") - 1);
    piece.loud.push(10 * (song.loud ?? 0));
    piece.peak.push(10 * (song.peak ?? 0));
    piece.added.push(piece.days.push(song.added ?? 20260101) - 1);
  });
  for (const name of ["title", "text", "file"]) piece[name] = piece[name].join("\n");
  const store = new qaudio.Store({ count: songs.length, centre: "artist", ...more });
  const ofName = (id, what) => songs.filter((song) => list(song[what]).some((name) => nameId(name) === id)).length;
  store.setNames({ ids: names.length ? [1, names.length] : [], name: names.join("\n"), sort: names.map(() => "").join("\n"), rank: rank(names), links: {}, pictures: {}, stands,
    songs: names.map((_, k) => ofName(k + 1, "artist") + ofName(k + 1, "show")), albums: names.map((_, k) => albums.filter((one) => one.of === k + 1).length) });
  const titles = albums.map((one) => one.title);
  const kinds = [...new Set(albums.map((one) => one.kind).filter(Boolean))];
  const covers = albums.map((one) => one.cover ?? "");
  store.setAlbums({ ids: albums.length ? [1, albums.length] : [], title: titles.join("\n"), rank: rank(titles), of: albums.map((one) => one.of), year: albums.map((one) => one.year),
    cover: covers.map((cover, k) => (cover ? k : -1)), covers, discs: albums.map((one) => one.discs), folder: titles.join("\n"), loud: albums.map((one) => 10 * one.loud),
    kind: albums.map((one) => (one.kind ? kinds.indexOf(one.kind) : -1)), kinds });
  store.add(piece);
  if (others.who.length) store.addCredits(0, others);
  if (listening) store.addListening(0, listening);
  return store.finish();
}
