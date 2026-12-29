// What stands in the middle. Each view is made from the address, and says its title, and its blocks: elements, and tiles
// and stills that draw what is seen.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;

  const YEARS = ["year", "years"];
  const capital = (word) => word[0].toUpperCase() + word.slice(1);
  /** `3 years · 41 videos · 2 h 12 min` */
  const facts = (...said) => said.filter(Boolean).flatMap((one, k) => (k ? [" · ", one] : [one]));
  const heading = (title, kind, ...said) => make("header.top", {}, kind && make("p.quiet", {}, kind), make("h1", {}, title), make("p.quiet", {}, facts(...said)));
  const videos = (store, rows) => rows.length && [qvideo.count(rows.length, store.said.words.video), qvideo.long(rows.reduce((all, row) => all + store.length[row], 0))];
  const tiles = (page, count, name, draw, more) => new qvideo.Tiles(page.middle, { count, draw, about: { "aria-label": name }, ...more });
  const tile = (kind, address, picture, name, more) => make(`a.tile${kind}`, { href: address }, picture, make("span.name", {}, name), make("span.more", {}, more));
  const yearOf = (store, row) => Math.floor(store.date[row] / 10000);

  function artist(page, store, name) {
    const { name: names, videos: many } = store.names;
    return tile(".person", page.address(store, { artist: names[name] }), store.portrait(name), names[name], qvideo.count(many[name], store.said.words.video));
  }

  /** A year, with a picture made of up to four stills. */
  function year(page, store, [one, count, stills]) {
    const picture = stills.length < 4 ? qvideo.picture(store.picture(stills[0]), String(one || "?"), ".wide") : make("span.picture.wide.mosaic", {}, stills.map((still) => make("img", { src: store.picture(still), alt: "", loading: "lazy", decoding: "async" })));
    return tile("", page.address(store, one ? { year: one } : { view: "undated" }), picture, one ? String(one) : "Without a date", qvideo.count(count, store.said.words.video));
  }

  /** Headings for rows that are in order: one wherever `of(row)` is another. */
  function headings(rows, of, about) {
    const found = [];
    let last;
    rows.forEach((row, at) => {
      const now = of(row);
      if (at && now === last) return;
      last = now;
      found.push({ at, now });
    });
    return found.map(({ at, now }, k) => ({ at, ...about(now, (found[k + 1]?.at ?? rows.length) - at) }));
  }

  const nothing = (page, store, text) => ({ title: text, blocks: [make("div.nothing", {}, make("p", {}, text), make("a.button", { href: page.address(store, {}) }, "Show everything"))] });

  const views = {
    home(page, store) {
      const everyone = store.byDay ? views.years(page, store) : views.artists(page, store);
      const { count, seconds, words } = store.said;
      return { title: "", blocks: [heading(store.said.title, null, qvideo.count(count, words.video), qvideo.long(seconds)), make("h2", {}, everyone.title), everyone.blocks.at(-1)] };
    },

    artists(page, store) {
      const all = store.artists();
      return { title: "Artists", blocks: [heading("Artists", null, qvideo.count(all.length, store.said.words.centre)), tiles(page, all.length, "Artists", (k) => artist(page, store, all[k]))] };
    },

    /** The years, the last first. */
    years(page, store) {
      const all = store.said.years.toReversed();
      return { title: "Years", blocks: [heading("Years", null, qvideo.count(all.filter(([one]) => one).length, YEARS)), tiles(page, all.length, "Years", (k) => year(page, store, all[k]), { wide: true, least: 220 })] };
    },

    videos(page, store) {
      const rows = store.order;
      const title = capital(store.said.words.video[1]);
      return { title, blocks: [heading(title, null, ...(videos(store, rows) || [])), new qvideo.Grid(page, store, rows, { name: title })] };
    },

    artist(page, store, state) {
      const name = store.named(state.artist);
      if (name < 0) return nothing(page, store, `“${state.artist}” is not here.`);
      const rows = store.byName.of(name);
      const title = store.names.name[name];
      return { title, blocks: [heading(title, "Artist", ...(videos(store, rows) || [])), new qvideo.Grid(page, store, rows, { name: title, within: "artist" })] };
    },

    /** A year: its days, one beneath another. */
    year(page, store, state) {
      const rows = store.byDay ? store.between(Number(state.year) * 10000, Number(state.year) * 10000 + 9999) : store.order.filter((row) => yearOf(store, row) === Number(state.year));
      if (!rows.length) return nothing(page, store, `There is nothing from ${state.year}.`);
      const days = store.byDay ? headings(rows, (row) => store.date[row], (day, many) => ({ title: qvideo.day(day), address: page.address(store, { day: qvideo.dayAsText(day) }), said: many > 1 && qvideo.count(many, store.said.words.video) })) : [];
      return { title: state.year, blocks: [heading(state.year, "Year", ...videos(store, rows)), new qvideo.Grid(page, store, rows, { name: state.year, headings: days, within: "day" })] };
    },

    day(page, store, state) {
      const [year, month = 0, day = 0] = state.day.split("-").map(Number);
      const from = year * 10000 + month * 100 + day;
      const rows = store.byDay ? store.between(from, from) : store.order.subarray(0, 0);
      const title = qvideo.day(from);
      if (!rows.length) return nothing(page, store, `There is nothing from ${title}.`);
      return { title, blocks: [heading(title, null, ...videos(store, rows)), new qvideo.Grid(page, store, rows, { name: title, within: "day" })] };
    },

    undated(page, store) {
      const rows = store.order.filter((row) => !store.date[row]);
      return { title: "Without a date", blocks: [heading("Without a date", null, ...(videos(store, rows) || [])), new qvideo.Grid(page, store, rows, { name: "Without a date" })] };
    },

    /** Everything a query finds. */
    found(page, store, state) {
      const rows = store.search.find(qvideo.query.parse(state.q));
      return { title: state.q, blocks: [heading(state.q, "Search", ...(videos(store, rows) || ["Nothing was found."])), new qvideo.Grid(page, store, rows, { name: "What was found" })] };
    },

    /** One video, beneath the screen on which it is watched: what it is, and what goes with it. */
    video(page, store, state) {
      const row = store.find(state.video);
      if (row < 0) return nothing(page, store, "This video is not here.");
      const [name, more] = qvideo.said(store, row);
      const rows = qvideo.company(store, row);
      const beside = store.byDay ? (store.date[row] ? `More of ${qvideo.day(store.date[row])}` : "More without a date") : "More by them";
      return { title: name, watched: row, blocks: [heading(name, null, more), ...(rows.length > 1 ? [make("h2", {}, beside), new qvideo.Grid(page, store, rows, { name: beside, within: store.byDay ? "day" : "artist" })] : [])] };
    },
  };

  /** What goes with a video, and it itself: all of its day, or of its artist. */
  qvideo.company = (store, row) => {
    if (store.byDay) return store.between(store.date[row], store.date[row]);
    return store.centre[row] < 0 ? Uint32Array.of(row) : store.byName.of(store.centre[row]);
  };

  /** 20040704 as `2004-07-04`, as far as it is known. */
  qvideo.dayAsText = (day) => {
    const [year, month, date] = [Math.floor(day / 10000), Math.floor(day / 100) % 100, day % 100];
    return [year, month, date].filter(Boolean).map((part) => String(part).padStart(2, "0")).join("-");
  };

  /** The views a vault offers on the left, by the names in its `purpose.yaml`, as far as this page has them. */
  qvideo.offered = (said) => [["home", "Home"], ...said.views.filter((view) => views[view]).map((view) => [view, capital(view)])];

  /** What an address shows of a vault. */
  qvideo.view = (page, store, state) => {
    const kind = ["video", "artist", "day", "year"].find((one) => state[one]) ?? (state.q ? "found" : views[state.view] ? state.view : "home");
    if (!store.whole && !["home", "artists", "years"].includes(kind)) return page.waiting();
    try {
      return views[kind](page, store, state);
    } catch (error) {
      if (!(error instanceof qvideo.QueryError)) throw error;
      return { title: "Search", blocks: [heading("Search"), make("div.nothing", { role: "alert" }, make("p", {}, error.message))] };
    }
  };
})(typeof window === "undefined" ? globalThis : window);
