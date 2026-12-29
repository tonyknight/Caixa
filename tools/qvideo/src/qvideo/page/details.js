// Everything that is known about one video, in a window of its own.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;
  const PICTURES = { h264: "H.264", hevc: "H.265", h263: "H.263", av1: "AV1", vp8: "VP8", vp9: "VP9", mpeg1video: "MPEG-1", mpeg2video: "MPEG-2", mpeg4: "MPEG-4", dvvideo: "DV", mjpeg: "Motion JPEG", prores: "ProRes", wmv3: "Windows Media", vc1: "VC-1", theora: "Theora" };
  const SOUNDS = { aac: "AAC", mp3: "MP3", mp2: "MP2", ac3: "Dolby Digital", eac3: "Dolby Digital Plus", dts: "DTS", opus: "Opus", vorbis: "Vorbis", flac: "FLAC", alac: "Apple Lossless", wmav2: "Windows Media" };

  const size = (bytes) => (bytes < 1e6 ? `${Math.ceil(bytes / 1e3)} KB` : bytes < 1e9 ? `${(bytes / 1e6).toFixed(1)} MB` : `${(bytes / 1e9).toFixed(2)} GB`);
  const kind = (names, one) => one && (names[one] ?? (one.startsWith("pcm") ? "uncompressed" : one.toUpperCase()));
  /** When it was, from minutes since 2000, where the reader is. */
  const when = (minutes) => {
    const at = new Date(Date.UTC(2000, 0, 1) + minutes * 60000);
    return `${qvideo.day(at.getFullYear() * 10000 + (at.getMonth() + 1) * 100 + at.getDate())}, ${at.toLocaleTimeString([], { timeStyle: "short" })}`;
  };

  /** What a column of the database is called here. */
  const NAMES = { cx_title: "Title", cx_caption: "Caption", cx_note: "Note", cx_date: "Date", cx_time: "Time", cx_stars: "Stars", artist: "Artist", guest: "Guest", genre: "Genre", tag: "Tags" };
  const name = (column) => NAMES[column] ?? column.replace(/^cx_/, "").replaceAll("_", " ").replace(/^./, (first) => first.toUpperCase());

  /** What there is to say, as `[heading, [[name, what it is]]]`. `said`: what stands in its piece. */
  function told(page, store, row, said) {
    const { byDay } = store;
    const tags = (of) => page.commas(store.tagsOf(row, of).map((tag) => page.tagLink(store, tag)));
    const artists = (role) => page.commas(store.who(row, role).map((one) => page.artistLink(store, one)));
    const place = said.cx_latitude !== undefined && `${said.cx_latitude.toFixed(5)}, ${said.cx_longitude.toFixed(5)}`;
    const picture = [kind(PICTURES, said.picture_kind), said.width && `${said.width} × ${said.height}`, said.frame_rate && `${Math.round(said.frame_rate * 100) / 100} pictures a second`, said.bit_rate && `${(said.bit_rate / 1e6).toFixed(1)} Mbit/s`];
    const losing = (said.conflicts ?? []).map(([field, tag, value]) => [name(field), [value, make("span.quiet", {}, ` in ${tag}${said.sources?.[field] ? `; ${said.sources[field]} was believed` : ""}`)]]);
    return [
      ["", [
        ["Artist", artists("artist")], ["Guest", artists("guest")], ["People", byDay && tags(qvideo.PERSON)], ["Subjects", byDay && tags(qvideo.SUBJECT)], ["Tags", byDay && tags(0)],
        ["Date", qvideo.day(store.date[row])], ["Time", qvideo.clock(store.time[row])], ["Genre", page.commas(store.genres.list[store.genre[row]].map((genre) => page.genreLink(store, genre)))],
        ["Note", store.notes.get(row)], ["Caption", said.cx_caption], ["Place", [said.cx_place, place].filter(Boolean).join(" · ")], ["Camera", [said.cx_camera_make, said.cx_camera_model].filter(Boolean).join(" ")],
      ]],
      ["Watching", [
        ["Added", store.added[row] > 0 && qvideo.day(store.added[row])], ["Watched", store.plays[row] > 0 && (store.plays[row] === 1 ? "once" : `${qvideo.number(store.plays[row])} times`)],
        ["Last watched", store.last[row] > 0 && when(store.last[row])], ["Stars", store.stars[row] > 0 && `${store.stars[row]} of 5`], ["Goes on at", store.place[row] > 0 && qvideo.time(store.place[row])],
      ]],
      ["The file", [
        ["Where", store.path(row)], ["Came as", said.came_as], ["Picture", picture.filter(Boolean).join(", ")], ["Sound", kind(SOUNDS, said.sound_kind) ?? "none"], ["Length", qvideo.time(store.length[row])], ["Size", said.file_size_bytes && size(said.file_size_bytes)],
        ["Plays in", ["no browser", "some browsers", "every browser"][store.browser[row]]], ["Not readable", said.read_error],
      ]],
      ["What other places say", losing],
    ].map(([title, all]) => [title, all.filter(([, value]) => (Array.isArray(value) ? value.length : value))]).filter(([, all]) => all.length);
  }

  /** Show it. The window is there at once, and fills when the piece has come. */
  qvideo.details = async (page, store, row) => {
    const [title, by] = qvideo.said(store, row);
    const inside = make("div.telling", {}, make("p.quiet", { role: "status" }, "Reading…"));
    const close = () => dialog.close();
    const dialog = make("dialog.asking.wide-one", { "aria-label": title, onclick: (event) => (event.target === dialog || event.target.closest("a")) && close() },
      make("header", {}, qvideo.picture(store.still(row), title, ".wide"), make("div", {}, make("h2", {}, title), make("p.quiet", {}, by)),
        make("button.round", { type: "button", "aria-label": "Close", title: "Close", onclick: close }, qvideo.icon("close"))), inside);
    dialog.addEventListener("close", () => dialog.remove());
    document.body.append(dialog);
    dialog.showModal();
    try {
      const { [store.id[row]]: said = {} } = await qvideo.load(`${store.base}.qvideo/page/data/details/${Math.floor(store.id[row] / store.said.details)}.js`);
      inside.replaceChildren(...told(page, store, row, said).flatMap(([heading, all]) => [...(heading ? [make("h3", {}, heading)] : []), make("dl", {}, all.map(([what, value]) => [make("dt", {}, what), make("dd", {}, value)]))]));
    } catch (error) {
      inside.replaceChildren(make("p", { role: "alert" }, error.message));
    }
  };
})(typeof window === "undefined" ? globalThis : window);
