// What stands in the middle. Each view is made from the address, and says its title, and its blocks: elements, and tiles
// and stills that draw what is seen; and the letters to jump along. A query, `q`, narrows any view that stands on the left:
// `#view=artists&q=genre:Jazz`. By itself it is a page of everything it finds.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;

  const YEARS = ["year", "years"];
  const WIDE = { wide: true, least: 220 };
  const capital = (word) => word[0].toUpperCase() + word.slice(1);
  /** `3 years · 41 videos · 2 h 12 min` */
  const facts = (...said) => said.filter(Boolean).flatMap((one, k) => (k ? [" · ", one] : [one]));
  const heading = (title, kind, ...said) => make("header.top", {}, kind && make("p.quiet", {}, kind), make("h1", {}, title), make("p.quiet", {}, facts(...said)));
  const videos = (store, rows) => rows.length && [qvideo.count(rows.length, store.said.words.video), qvideo.long(rows.reduce((all, row) => all + store.length[row], 0))];
  const tiles = (page, count, name, draw, more) => new qvideo.Tiles(page.middle, { count, draw, about: { "aria-label": name }, ...more });
  const tile = (kind, address, picture, name, more) => make(`a.tile${kind}`, { href: address }, picture, make("span.name", {}, name), make("span.more", {}, more));
  const yearOf = (store, row) => Math.floor(store.date[row] / 10000);

  function artist(page, store, name, count) {
    const { name: names, videos: many } = store.names;
    return tile(".person", page.address(store, { artist: names[name] }), store.portrait(name), names[name], qvideo.count(count ?? many[name], store.said.words.video));
  }

  /** A year, with a picture made of up to four stills. */
  function year(page, store, [one, count, stills], q) {
    const address = q ? { q: `${q} ${one ? `year:${one}` : "missing:year"}` } : one ? { year: one } : { view: "undated" };
    return tile("", page.address(store, address), mosaic(store, stills, String(one || "?")), one ? String(one) : "Without a date", qvideo.count(count, store.said.words.video));
  }

  /** Years or decades with up to four stills of each. `of(row)`: that of a video, as `named` says it of one of them. */
  function stilled(store, rows, found, of, named = ({ value }) => Number(value)) {
    const place = new Map(found.map((one, k) => [named(one), k]));
    const stills = qvideo.stillsOf(store, found.length, rows, (row, put) => store.date[row] >= 10000 && put(place.get(of(row))));
    return found.map((one, k) => ({ ...one, stills: stills[k] }));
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

  /** One line of tiles or stills beneath a heading, and a link to all of them where there are more. */
  function line(page, title, count, address, draw, looks, many = count) {
    const all = address && make("a.all", { href: address, "aria-label": `All ${title.toLowerCase()}` }, `All ${qvideo.number(many)}`);
    return [make("h2.with", {}, title, all), tiles(page, count, title, draw, { lines: 1, all, ...looks })];
  }
  const shelf = (page, store, title, rows) => (rows.length ? [make("h2", {}, title), new qvideo.Grid(page, store, rows, { name: title, lines: 1 })] : []);

  /** Something with a picture made of up to four stills. */
  const mosaic = (store, stills, name) =>
    stills.length < 4 ? qvideo.picture(store.picture(stills[0]), name, ".wide") : make("span.picture.wide.mosaic", {}, stills.map((still) => make("img", { src: store.picture(still), alt: "", loading: "lazy", decoding: "async" })));

  /** Links that say how a view is sorted. */
  const orders = (page, store, state) => {
    const [plays, stars] = [store.told.has("plays"), store.told.has("stars")];
    const first = store.byDay ? [["", "By day"], ["-date", "Latest first"]] : [["", "By artist"], ["title", "By title"], ["-year", "Newest first"], ["year", "Oldest first"]];
    const ways = [...first, ["-added", "Lately added"], ...(plays ? [["-plays", "Most watched"]] : []), ...(stars ? [["-stars", "Most stars"]] : []), ["-length", "Longest"]];
    return make("nav.orders", { "aria-label": "Order" }, ways.map(([sort, name]) => make("a", { href: page.address(store, { ...state, vault: undefined, sort }), "aria-current": (state.sort ?? "") === sort && "true", "data-hold": `by ${sort}` }, name)));
  };

  /** The videos an address asks for. */
  const asksFor = (store, state) => (state.q ? store.search.find(qvideo.query.parse(state.q)) : store.order);

  /** Videos in the order that is asked for, how they are sorted above them, and the letters to jump along. */
  function sorted(page, store, all, state, name) {
    const rows = qvideo.sort.sorted(store, all, state.sort);
    const grid = new qvideo.Grid(page, store, rows, { name });
    const of = qvideo.sort.letterOf(store, rows, state.sort);
    return { blocks: [...(rows.length > 1 ? [orders(page, store, state)] : []), grid], letters: of && { count: rows.length, of, go: (k) => grid.jump(k) } };
  }

  const nothing = (page, store, text) => ({ title: text, blocks: [make("div.nothing", {}, make("p", {}, text), make("a.button", { href: page.address(store, {}) }, "Show everything"))] });

  const views = {
    /** The first page: what there is, what one goes on with or watched lately, what is new, and everyone. At home the last
     * years come before the rest, as a line. */
    home(page, store) {
      const everyone = store.byDay ? views.years(page, store, {}) : views.artists(page, store, {});
      const { count, seconds, words } = store.said;
      const top = heading(store.said.title, null, !store.byDay && store.names && qvideo.count(store.artists().length, words.centre), qvideo.count(count, words.video), qvideo.long(seconds));
      const [figures, rest] = qvideo.dashboard(page, store);
      const [begun, lately, most, fresh] = store.whole ? [qvideo.begun(store), qvideo.lately(store), qvideo.most(store, 20), qvideo.arrived(store)] : [[], [], [], []];
      const [before, after] = [[...shelf(page, store, "Go on", begun), ...shelf(page, store, "Watched lately", lately)], [...rest, ...(most.length >= 5 ? shelf(page, store, "Watched most", most) : []), ...shelf(page, store, "New", fresh)]];
      if (store.byDay && store.whole) {
        const all = store.said.years.toReversed();
        return { title: "", blocks: [top, ...figures, ...before, ...line(page, "Years", all.length, page.address(store, { view: "years" }), (k) => year(page, store, all[k]), WIDE, all.filter(([one]) => one).length), ...after] };
      }
      return { ...everyone, title: "", blocks: [top, ...figures, ...before, ...after, make("h2", {}, everyone.title), everyone.blocks.at(-1)] };
    },

    artists(page, store, state) {
      const found = state.q ? qvideo.among(store, asksFor(store, state), "artist") : Array.from(store.artists(), (place) => ({ place }));
      const all = tiles(page, found.length, "Artists", (k) => artist(page, store, found[k].place, found[k].count));
      return {
        title: "Artists", blocks: [heading("Artists", null, qvideo.count(found.length, store.said.words.centre)), all],
        letters: { count: found.length, of: (k) => qvideo.sort.letter(store.names.sort[found[k].place]), go: (k) => all.jump(k) },
      };
    },

    /** The years, the last first; those a query finds. */
    years(page, store, state) {
      const some = state.q && asksFor(store, state);
      const found = some && qvideo.among(store, some, "year").reverse();
      const all = found ? stilled(store, some, found, (row) => yearOf(store, row)).map((one) => [Number(one.value), one.count, one.stills]) : store.said.years.toReversed();
      return { title: "Years", blocks: [heading("Years", null, qvideo.count(all.filter(([one]) => one).length, YEARS)), tiles(page, all.length, "Years", (k) => year(page, store, all[k], state.q), WIDE)] };
    },

    videos(page, store, state) {
      const rows = asksFor(store, state);
      const title = capital(store.said.words.video[1]);
      const { blocks, letters } = sorted(page, store, rows, state, title);
      return { title, blocks: [heading(title, null, ...(videos(store, rows) || ["Nothing was found."])), ...blocks], letters };
    },

    genres(page, store, state) {
      const rows = asksFor(store, state);
      const found = qvideo.among(store, rows, "genre");
      const place = new Map(found.map(({ value }, k) => [value, k]));
      const sets = store.genres.list.map((some) => some.map((genre) => place.get(genre)).filter((one) => one !== undefined));
      const stills = qvideo.stillsOf(store, found.length, rows, (row, put) => sets[store.genre[row]].forEach(put));
      const all = tiles(page, found.length, "Genres", (k) => tile("", page.asks(store, "genre", found[k].value), mosaic(store, stills[k], found[k].value), found[k].value, qvideo.count(found[k].count, store.said.words.video)), WIDE);
      const none = make("p.nothing", {}, "No video here says its genre.");
      return { title: "Genres", blocks: [heading("Genres", null, found.length > 0 && qvideo.count(found.length, ["genre", "genres"])), found.length ? all : none], letters: { count: found.length, of: (k) => qvideo.sort.letter(found[k].value), go: (k) => all.jump(k) } };
    },

    decades(page, store, state) {
      const rows = asksFor(store, state);
      const all = stilled(store, rows, qvideo.decades(qvideo.among(store, rows, "year")).reverse(), (row) => Math.floor(yearOf(store, row) / 10) * 10, ({ years }) => years[0]);
      const draw = (k) => tile("", page.asks(store, "year", all[k].years.join("..")), mosaic(store, all[k].stills, all[k].value), all[k].value, qvideo.count(all[k].count, store.said.words.video));
      return { title: "Decades", blocks: [heading("Decades", null, qvideo.count(all.length, ["decade", "decades"])), tiles(page, all.length, "Decades", draw, WIDE)] };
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

    /** Everything a query finds: who, and the videos. */
    found(page, store, state) {
      const rows = asksFor(store, state);
      const [title, kind] = asked(store, qvideo.query.parse(state.q));
      const top = heading(title, kind, ...(videos(store, rows) || ["Nothing was found."]));
      if (!rows.length) return { title, blocks: [top] };
      const most = (field) => qvideo.among(store, rows, field).sort((one, other) => other.count - one.count);
      const who = store.byDay ? [] : most("artist");
      const everyone = who.length > 1 ? line(page, "Artists", who.length, page.address(store, { view: "artists", q: state.q }), (k) => artist(page, store, who[k].place, who[k].count)) : [];
      const { blocks, letters } = sorted(page, store, rows, state, "What was found");
      return { title, blocks: [top, ...everyone, ...(everyone.length ? [make("h2", {}, capital(store.said.words.video[1]))] : []), ...blocks], letters };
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

  /** What a query asks for, in words: its title, and the kind of thing it is. */
  function asked(store, parts) {
    const [{ field, values, not }] = parts;
    if (field === null && !parts.some((part) => part.field || part.not)) return [`“${parts.flatMap((part) => part.values).join(" ")}”`, "Search"];
    if (parts.length > 1 || not || values.length > 1) return ["Search", null];
    const [value] = values;
    const [, from, to] = /^(\d{3}0)\.\.(\d{3}9)$/.exec(value) ?? [];
    if (field === "year" && from && Number(to) === Number(from) + 9) return [`${from}s`, "Decade"];
    if (field === "year" && /^\d+$/.test(value)) return [value, "Year"];
    if (field === "genre") return [store.genres.list.flat().find((one) => qvideo.key(one) === qvideo.key(value)) ?? value, "Genre"];
    if (field === "artist") return [store.names.name[store.named(value)] ?? value, "Artist"];
    if (field === "with" || field === "tag") return [store.tags.name[store.tagNamed(value)] ?? value, field === "with" ? "With" : "Tag"];
    return ["Search", null];
  }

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
    const kind = ["video", "artist", "day", "year"].find((one) => state[one]) ?? (views[state.view] ? state.view : state.q ? "found" : "home");
    if (!store.whole && (state.q || !["home", "artists", "years"].includes(kind))) return page.waiting();
    try {
      return views[kind](page, store, state);
    } catch (error) {
      if (!(error instanceof qvideo.QueryError)) throw error;
      return { title: "Search", blocks: [heading("Search"), make("div.nothing", { role: "alert" }, make("p", {}, error.message))] };
    }
  };
})(typeof window === "undefined" ? globalThis : window);
