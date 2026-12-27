// Everything that is known about one recording, in a window of its own; and the words of all songs, which are
// read only when somebody looks for them.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;
  const KINDS = { mp3: "MP3", aac: "AAC", flac: "FLAC", wav: "WAV", alac: "Apple Lossless", aiff: "AIFF", vorbis: "Ogg Vorbis", opus: "Opus", wma: "Windows Media", wavpack: "WavPack" };
  const TIME = /\[\d+:\d\d(?:[.:]\d+)?\]/g; // when a line is sung

  const size = (bytes) => (bytes < 1e6 ? `${Math.ceil(bytes / 1e3)} KB` : `${(bytes / 1e6).toFixed(1)} MB`);
  const kind = (qaudio.kindOf = (one) => KINDS[one] ?? one?.toUpperCase());
  const day = (date) => qaudio.day(Number(date.replaceAll("-", "").padEnd(8, "0")));
  const channels = { 1: "mono", 2: "stereo" };
  const of = (number, count) => number && (count ? `${number} of ${count}` : String(number));
  /** When it was, from minutes since 2000, where the reader is. */
  const when = (minutes) => {
    const at = new Date(Date.UTC(2000, 0, 1) + minutes * 60000);
    return `${qaudio.day(at.getFullYear() * 10000 + (at.getMonth() + 1) * 100 + at.getDate())}, ${at.toLocaleTimeString([], { timeStyle: "short" })}`;
  };

  /** What a column of the database is called here. */
  const NAMES = {
    cx_title: "Title", cx_subtitle: "Subtitle", cx_album: "Album", cx_grouping: "Grouping", cx_comment: "Comment", cx_description: "Description", cx_language: "Language", cx_isrc: "ISRC", cx_bpm: "Beats a minute",
    cx_date: "Date", cx_date_released: "Released", cx_date_first_released: "First released", cx_date_recorded: "Recorded", cx_date_broadcast: "On the air", cx_date_purchased: "Bought",
    cx_track_number: "Track", cx_disc_number: "Disc", cx_stars: "Stars",
  };
  const name = (column) => NAMES[column] ?? qaudio.roleOf(column.replace(/^cx_/, "").replaceAll("_", " "));

  /** What there is to say, as `[heading, [[name, what it is]]]`. `said`: what stands in its piece. */
  function told(page, store, row, said) {
    const album = store.album[row];
    const date = (column) => [NAMES[column], said[column] && day(said[column])];
    const text = (column) => [NAMES[column], said[column]];
    const people = new Map();
    for (const { name: who, role, detail } of store.credits(row)) {
      if (!people.has(role)) people.set(role, []);
      people.get(role).push([make("a", { href: page.address(store, { [store.said.centre]: store.names.name[who] }) }, store.names.name[who]), detail && ` (${detail})`]);
    }
    const lines = { artist: "Artist", guest: "Guest", show: "Show" };
    const sound = [kind(said.sound_kind), said.bit_rate && `${Math.round(said.bit_rate / 1000)} kbit/s`, said.sample_rate && `${said.sample_rate / 1000} kHz`, said.bit_depth && `${said.bit_depth} bits`, channels[said.channels] ?? (said.channels && `${said.channels} channels`)];
    const losing = (said.conflicts ?? []).map(([field, tag, value]) => [name(field), [value, make("span.quiet", {}, ` in ${tag}${said.sources?.[field] ? `; ${said.sources[field]} was believed` : ""}`)]]);
    return [
      ["", [
        ...[...people].map(([role, who]) => [lines[role] ?? qaudio.roleOf(role), page.commas(who)]),
        ["Album", album >= 0 && page.albumLink(store, album)],
        ["Track", of(store.track[row], said.cx_track_count)], ["Disc", (said.cx_disc_count > 1 || store.disc[row] > 1) && of(store.disc[row], said.cx_disc_count)],
        ["Date", !said.cx_date_released && !said.cx_date_broadcast && !said.cx_date_first_released && !said.cx_date_recorded && qaudio.day(store.date[row])],
        date("cx_date_broadcast"), date("cx_date_first_released"), date("cx_date_released"), date("cx_date_recorded"), date("cx_date_purchased"),
        ["Genre", page.commas(store.genres.list[store.genre[row]].map((genre) => page.link(store, "genre", genre)))],
        text("cx_subtitle"), text("cx_grouping"), text("cx_language"), text("cx_bpm"), text("cx_isrc"), text("cx_description"), text("cx_comment"),
      ]],
      ["Listening", [
        ["Added", store.added[row] > 0 && qaudio.day(store.added[row])], ["Played", store.plays[row] > 0 && (store.plays[row] === 1 ? "once" : `${qaudio.number(store.plays[row])} times`)],
        ["Last played", store.last[row] > 0 && when(store.last[row])], ["Stars", store.stars[row] > 0 && `${store.stars[row]} of 5`],
        ["Heard", store.heard[row] > 0 && when(store.heard[row])], ["Go on", store.speech?.left(row)],
      ]],
      ["The file", [
        ["Where", said.file_path], ["Sound", sound.filter(Boolean).join(", ")], ["Length", qaudio.time(store.length[row])], ["Size", said.file_size_bytes && size(said.file_size_bytes)],
        ["Converted from", kind(said.converted_from)], ["Loudness", said.loudness_lufs && `${said.loudness_lufs.toFixed(1)} LUFS, ${(said.loudest_peak_dbfs ?? 0).toFixed(1)} dB at its loudest`],
        ["Not readable", said.read_error],
      ]],
      ["What other tags say", losing],
    ].map(([title, all]) => [title, all.filter(([, value]) => (Array.isArray(value) ? value.length : value))]).filter(([, all]) => all.length);
  }

  /** Show it. The window is there at once, and fills when the piece has come. */
  qaudio.details = async (page, store, row) => {
    const title = store.title(row);
    const inside = make("div.telling", {}, make("p.quiet", { role: "status" }, "Reading…"));
    const close = () => dialog.close();
    const dialog = make("dialog.asking.wide", { "aria-label": title, onclick: (event) => (event.target === dialog || event.target.closest("a")) && close() },
      make("header", {}, qaudio.picture(store.picture(store.cover(row)), title), make("div", {}, make("h2", {}, title), make("p.quiet", {}, page.commas(store.who(row, store.said.centre).map((one) => store.names.name[one])))),
        make("button.round", { type: "button", "aria-label": "Close", title: "Close", onclick: close }, "×")), inside);
    dialog.addEventListener("close", () => dialog.remove());
    document.body.append(dialog);
    dialog.showModal();
    const piece = async (what, each) => (await qaudio.load(`${store.base}.qaudio/page/data/${what}/${Math.floor(store.id[row] / each)}.js`))[store.id[row]];
    try {
      const said = (await piece("details", store.said.details)) ?? {};
      const words = said.lyrics && (await piece("lyrics", store.said.lyrics.each));
      inside.replaceChildren(
        ...told(page, store, row, said).flatMap(([heading, all]) => [...(heading ? [make("h3", {}, heading)] : []), make("dl", {}, all.map(([what, value]) => [make("dt", {}, what), make("dd", {}, value)]))]),
        ...(words ? [make("h3", {}, "Lyrics"), make("p.words", {}, words.replace(TIME, "").trim())] : []));
    } catch (error) {
      inside.replaceChildren(make("p", { role: "alert" }, error.message));
    }
  };

  /** Read the words of every song, once, for `lyrics:` in the search. */
  qaudio.readLyrics = (store) =>
    (store.readingLyrics ??= (async () => {
      const rows = new Map();
      store.id.forEach((id, row) => rows.set(id, row));
      const found = new Map();
      const pieces = store.said.lyrics.pieces.map((number) => qaudio.load(`${store.base}.qaudio/page/data/lyrics/${number}.js`));
      for (const piece of pieces) for (const [id, text] of Object.entries(await piece)) if (rows.has(Number(id))) found.set(rows.get(Number(id)), qaudio.words(text.replace(TIME, " ")));
      store.lyrics = found;
    })());
})(typeof window === "undefined" ? globalThis : window);
