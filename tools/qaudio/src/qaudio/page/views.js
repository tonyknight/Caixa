// What stands in the middle: artists, an artist, albums, an album, songs. Each view is made from the
// address, and says its title and its blocks: elements, and lists and tiles that draw what is seen.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make, icon } = qaudio;

  const capital = (word) => word[0].toUpperCase() + word.slice(1);
  /** `3 albums · 41 songs · 2 h 12 min` */
  const facts = (...said) => said.filter(Boolean).flatMap((one, k) => (k ? [" · ", one] : [one]));
  const sum = (store, rows) => rows.reduce((all, row) => all + store.length[row], 0);
  const heading = (title, ...said) => make("header.top", {}, make("h1", {}, title), make("p.quiet", {}, facts(...said)));

  /** Buttons that play all of something. */
  function playing(page, store, rows) {
    const button = (name, label, act) => make(`button.button.${name}`, { type: "button", onclick: act, disabled: !rows.length }, icon(name), label);
    return make("div.actions", {}, button("play", "Play", () => page.play(store, rows)), button("shuffle", "Shuffle", () => page.play(store, rows, undefined, true)));
  }

  function person(page, store, name) {
    const { name: names, albums, songs } = store.names;
    const said = albums[name] ? qaudio.count(albums[name], ["album", "albums"]) : qaudio.count(songs[name], store.said.words.recording);
    return make("a.tile.person", { href: page.address({ [store.said.centre]: names[name] }) }, store.portrait(name), make("span.name", {}, names[name]), make("span.more", {}, said));
  }

  function album(page, store, one, by = false) {
    const { title, cover, year } = store.albums;
    const said = by ? store.owner(one) || "No artist" : year[one] || "No year";
    return make("a.tile", { href: page.albumAddress(store, one) }, qaudio.picture(store.picture(cover[one]), title[one]), make("span.name", {}, title[one]), make("span.more", {}, String(said)));
  }

  const nothing = (page, text) => ({ title: text, blocks: [make("div.nothing", {}, make("p", {}, text), make("a.button", { href: page.address({}) }, "Show everything"))] });

  const views = {
    /** Everyone in the centre: artists, or shows. */
    centre(page, store) {
      const all = store.centred();
      const title = capital(store.said.words.centre[1]);
      return { title, blocks: [
        heading(title, qaudio.count(all.length, store.said.words.centre), qaudio.count(store.said.count, store.said.words.recording), qaudio.long(store.said.seconds)),
        new qaudio.Tiles(page.middle, { count: all.length, draw: (k) => person(page, store, all[k]), about: { "aria-label": title } }),
      ] };
    },

    albums(page, store) {
      const { order, count } = store.albums;
      return { title: "Albums", blocks: [
        heading("Albums", qaudio.count(count, ["album", "albums"])),
        new qaudio.Tiles(page.middle, { count, draw: (k) => album(page, store, order[k], true), about: { "aria-label": "Albums" } }),
      ] };
    },

    songs(page, store) {
      const title = capital(store.said.words.recording[1]);
      if (!store.whole) return page.waiting(title);
      return { title, blocks: [
        heading(title, qaudio.count(store.count, store.said.words.recording), qaudio.long(store.said.seconds)),
        playing(page, store, store.order),
        new qaudio.List(page, store, store.order, { columns: store.said.columns, name: title }),
      ] };
    },

    artist(page, store, state) {
      const said = state[store.said.centre] ?? state.artist;
      const name = store.named(said);
      if (name < 0) return nothing(page, `“${said}” is not here.`);
      const albums = store.albums.by.of(name);
      const rows = store.whole ? store.of(name) : [];
      const title = store.names.name[name];
      const head = make("header.about", {}, store.portrait(name, ".large"), make("div", {},
        make("p.quiet", {}, capital(store.said.words.centre[0])), make("h1", {}, title),
        make("p.quiet", {}, facts(albums.length && qaudio.count(albums.length, ["album", "albums"]), rows.length && qaudio.count(rows.length, store.said.words.recording), rows.length && qaudio.long(sum(store, rows)))),
        playing(page, store, rows)));
      const blocks = [head];
      if (albums.length) blocks.push(make("h2", {}, "Albums"), new qaudio.Tiles(page.middle, { count: albums.length, draw: (k) => album(page, store, albums[k]), about: { "aria-label": "Albums" } }));
      if (rows.length) {
        const recordings = capital(store.said.words.recording[1]);
        blocks.push(make("h2", {}, recordings), new qaudio.List(page, store, rows, { columns: store.said.columns.filter((column) => column !== "show"), name: recordings }));
      }
      return { title, blocks };
    },

    album(page, store, state) {
      const one = store.titled(state.album, state.artist, state.year);
      if (one < 0) return nothing(page, `“${state.album}” is not here.`);
      return views.oneAlbum(page, store, one);
    },

    oneAlbum(page, store, one, chosen = -1) {
      const { title, year, of, cover } = store.albums;
      const rows = store.whole ? store.inAlbum.of(one) : [];
      const headings = new Map();
      const discs = new Set([...rows].map((row) => store.disc[row]));
      if (discs.size > 1) rows.forEach((row, k) => (!k || store.disc[row] !== store.disc[rows[k - 1]]) && headings.set(k, `Disc ${store.disc[row] || 1}`));
      const others = of[one] < 0 || [...rows].some((row) => store.who(row, "artist").some((name) => name !== of[one]));
      const by = of[one] >= 0 ? page.links(store, [of[one]]) : [store.owner(one)];
      const blocks = [make("header.about", {}, qaudio.picture(store.picture(cover[one], "l"), title[one], ".large.square"), make("div", {},
        make("p.quiet", {}, "Album"), make("h1", {}, title[one]), make("p.by", {}, by),
        make("p.quiet", {}, facts(year[one] && String(year[one]), rows.length && qaudio.count(rows.length, store.said.words.recording), rows.length && qaudio.long(sum(store, rows)))),
        playing(page, store, rows)))];
      if (rows.length) {
        const list = new qaudio.List(page, store, rows, { columns: ["track", "title", ...(others ? ["artist"] : []), "length"], headings, name: title[one], headed: false });
        if (chosen >= 0) list.first = list.lines.indexOf(chosen);
        blocks.push(list);
      }
      return { title: title[one], blocks };
    },

    /** What a query finds. */
    found(page, store, state) {
      if (!store.whole) return page.waiting("Search");
      let rows;
      try {
        rows = page.search.find(qaudio.query.parse(state.q));
      } catch (error) {
        if (!(error instanceof qaudio.QueryError)) throw error;
        return { title: "Search", blocks: [heading("Search"), make("div.nothing", { role: "alert" }, make("p", {}, error.message))] };
      }
      const recordings = store.said.words.recording;
      const blocks = [heading("Search", qaudio.count(rows.length, recordings), rows.length && qaudio.long(sum(store, rows)))];
      if (rows.length) blocks.push(playing(page, store, rows), new qaudio.List(page, store, rows, { columns: store.said.columns, name: capital(recordings[1]) }));
      return { title: "Search", blocks };
    },

    /** A lasting link: the recording where it belongs. */
    recording(page, store, state) {
      if (!store.whole) return page.waiting("");
      const row = store.find(state.recording);
      if (row < 0) return nothing(page, "This recording is not here.");
      if (store.album[row] >= 0) return views.oneAlbum(page, store, store.album[row], row);
      const list = new qaudio.List(page, store, Uint32Array.of(row), { columns: store.said.columns, name: store.title(row) });
      list.first = 0;
      return { title: store.title(row), blocks: [heading(store.title(row)), list] };
    },
  };

  /** The view an address asks for, or its first when it asks for none. */
  qaudio.view = (page, store, state) => {
    const { centre, words } = store.said;
    if (state.q) return views.found(page, store, state);
    if (state.recording) return views.recording(page, store, state);
    if (state.album) return views.album(page, store, state);
    if (state.artist || state.show) return views.artist(page, store, state);
    const named = { [`${centre}s`]: views.centre, albums: views.albums, [words.recording[1]]: views.songs };
    return (named[state.view] ?? views.centre)(page, store);
  };

  /** What stands on the left, of what the purpose offers: `[view, its name]`. */
  qaudio.offered = ({ views: all, words, centre }) =>
    all.filter((view) => [`${centre}s`, "albums", words.recording[1]].includes(view)).map((view) => [view, capital(view)]);
})(typeof window === "undefined" ? globalThis : window);
