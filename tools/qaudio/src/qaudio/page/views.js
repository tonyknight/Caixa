// What stands in the middle. Each view is made from the address, and says its title, its blocks (elements,
// and lists and tiles that draw what is seen), the letters to jump along, and what `within` its blocks changes
// when something else plays. A query, `q`, narrows any view: `#view=albums&q=genre:Jazz`. By itself it is a
// page of everything it finds.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make, icon } = qaudio;

  const ALBUMS = ["album", "albums"];
  const MOST = 5; // songs that were played most
  const capital = (word) => word[0].toUpperCase() + word.slice(1);
  /** `3 albums · 41 songs · 2 h 12 min` */
  const facts = (...said) => said.filter(Boolean).flatMap((one, k) => (k ? [" · ", one] : [one]));
  const sum = (store, rows) => rows.reduce((all, row) => all + store.length[row], 0);
  const heading = (title, kind, ...said) => make("header.top", {}, kind && make("p.quiet", {}, kind), make("h1", {}, title), make("p.quiet", {}, facts(...said)));
  const songs = (store, rows) => rows.length && [qaudio.count(rows.length, store.said.words.recording), qaudio.long(sum(store, rows))];

  /** Buttons that play all of something. */
  function playing(page, store, rows, ...more) {
    const about = more.length && typeof more[0] === "object" && Array.isArray(more[0].menu) ? more.shift().menu : [];
    const button = (name, label, act) => make(`button.button.${name}`, { type: "button", onclick: act, disabled: !rows.length }, icon(name), label);
    return make("div.actions", {}, button("play", "Play", () => page.play(store, rows)), button("shuffle", "Shuffle", () => page.play(store, rows, undefined, true)),
      make("button.round", { type: "button", "aria-label": "More", title: "More", "aria-haspopup": "menu", disabled: !rows.length && !about.length, onclick: (event) => (rows.length ? page.menuFor(store, rows, event.currentTarget, { more: about }) : qaudio.menu(about, event.currentTarget)) }, icon("more")), more);
  }

  /** What the menu offers beside, with the service: notes on someone, or on an album; and a photo of someone. */
  const notes = (page, store, part, place) =>
    store.service ? [["Notes …", () => qaudio.note(page, store, part, place)], ...(part === "names" ? [["Photo …", () => qaudio.choosePhoto(page, store, place)]] : [])] : [];

  // --- tiles ---

  const tile = (kind, address, picture, name, more) => make(`a.tile${kind}`, { href: address }, picture, make("span.name", {}, name), make("span.more", {}, more));

  function person(page, store, name, count) {
    const { name: names, albums, songs } = store.names;
    const recordings = (many) => qaudio.count(many, store.said.words.recording);
    const said = count ? recordings(count) : albums[name] ? qaudio.count(albums[name], ALBUMS) : recordings(songs[name]);
    return qaudio.takesPhoto(store, name, tile(store.said.centre === "show" ? "" : ".person", page.address(store, { [store.said.centre]: names[name] }), store.portrait(name), names[name], said));
  }

  /** `said`: what stands beneath it; true for its artist. */
  function album(page, store, one, by = false) {
    const { title, cover, year } = store.albums;
    const { kind } = store.albums;
    const what = kind[one] && kind[one] !== "album" ? ` · ${kind[one] === "ep" ? "EP" : capital(kind[one])}` : "";
    const said = typeof by === "string" ? by : by ? store.owner(one) || "No artist" : `${year[one] || "No year"}${what}`;
    return tile("", page.albumAddress(store, one), qaudio.picture(store.picture(cover[one]), title[one]), title[one], String(said));
  }

  /** A song that is on no album. */
  function song(page, store, row) {
    const by = store.who(row, store.said.centre).map((name) => store.names.name[name]).join(", ");
    return tile("", page.address(store, { recording: store.mark(row) }), qaudio.picture(store.picture(store.cover(row)), store.title(row)), store.title(row), by);
  }

  /** An episode that was begun: a click goes on with it. */
  function begun(page, store, row) {
    const [title, show, left] = [store.title(row), store.who(row, "show").map((name) => store.names.name[name]).join(", "), store.speech.left(row)];
    const far = make("span.far", {}, make("span"));
    far.style.setProperty("--at", Math.min(1, store.place[row] / store.length[row]));
    return make("button.tile", { type: "button", "aria-label": `Go on with ${title}, ${left}`, onclick: () => page.play(store, Uint32Array.of(row)) },
      make("span.with", {}, qaudio.picture(store.picture(store.cover(row)), show || title), far), make("span.name", {}, title), make("span.more", {}, [left, show].filter(Boolean).join(" · ")));
  }

  /** The buttons of a show: where one goes on, and the first episode. They are made anew when something was heard. */
  function goingOn(page, store, rows, about) {
    const element = make("div");
    const marked = () => {
      const { speech } = store;
      const at = speech.goOn(rows);
      const button = (name, label, act) => make(`button.button${name}`, { type: "button", onclick: act }, icon("play"), label);
      const more = make("button.round", { type: "button", "aria-label": "More", title: "More", "aria-haspopup": "menu", onclick: (event) => page.menuFor(store, rows, event.currentTarget, { more: about }) }, icon("more"));
      const first = button(at < 0 ? ".play" : "", at < 0 ? "Play" : "From the first", () => page.play(store, rows, 0));
      const row = rows[at];
      element.replaceChildren(
        ...(at < 0 ? [] : [make("p.quiet.where", {}, facts(["Go on with ", make("span.name", {}, store.title(row))], qaudio.day(store.date[row]), speech.left(row)))]),
        make("div.actions", {}, at >= 0 && button(".play", "Go on", () => page.play(store, rows, at)), first, more));
    };
    marked();
    return { element, marked, measure() {}, place() {} };
  }

  /** Something with a picture made of up to four covers. */
  function mosaic(store, covers, name) {
    if (covers.length < 4) return qaudio.picture(store.picture(covers[0]), name);
    return make("span.picture.mosaic", {}, covers.map((cover) => make("img", { src: store.picture(cover), alt: "", loading: "lazy", decoding: "async" })));
  }

  /** A playlist's picture: the first covers on it. */
  qaudio.pictureOfList = (store, lists, list, more = "") => {
    const covers = new Set();
    for (const row of lists.rows(list)) {
      const cover = store.cover(row);
      if (cover && covers.add(cover).size === 4) break;
    }
    const picture = mosaic(store, [...covers], list.title);
    for (const one of more.split(".").filter(Boolean)) picture.classList.add(one);
    return picture;
  };

  const tiles = (page, count, name, draw, more) => new qaudio.Tiles(page.middle, { count, draw, about: { "aria-label": name }, ...more });

  /** One line of tiles beneath a heading, and a link to all of them where there are more. */
  function line(page, title, count, draw, address) {
    const all = address && make("a.all", { href: address, "aria-label": `All ${title.toLowerCase()}` }, `All ${qaudio.number(count)}`);
    return [make("h2.with", {}, title, all), tiles(page, count, title, draw, { lines: 1, all })];
  }

  const played = (many) => many > 0 && `played ${many === 1 ? "once" : `${qaudio.number(many)} times`}`;

  /** The songs that were played most, where there are enough to choose from. */
  function favourites(page, store, rows, columns) {
    const most = rows.length > MOST ? qaudio.most(store, rows, MOST) : [];
    return most.length ? [make("h2", {}, "Played most"), new qaudio.List(page, store, most, { columns, name: "Played most" })] : [];
  }

  /** Roles, and beside each who did it, or what. */
  const MANY = 14; // names after a role, until all are asked for

  /** Those who had a part in some episodes, those with the most first, and in how many. */
  function troupe(page, store, rows) {
    const said = ({ name, rows: all }) => make("span.who", {}, make("a", { href: page.asks(store, "with", store.names.name[name]) }, store.names.name[name]), make("span.quiet", {}, ` ${qaudio.number(all.length)}`));
    return qaudio.partsIn(store, rows).map(({ role, who }) => {
      const more = who.length > MANY + 3 && make("button.link", { type: "button", onclick: () => more.replaceWith(...who.slice(MANY).map(said)) }, `and ${qaudio.number(who.length - MANY)} more`);
      return [qaudio.roleOf(role), [(more ? who.slice(0, MANY) : who).map(said), more]];
    });
  }

  const credits = (lines) => make("dl.credits", {}, lines.map(([role, said]) => [make("dt", {}, role), make("dd", {}, said)]));

  /** Someone's part in the whole vault: on how many recordings, and on which albums. */
  function whole(page, store, name, role, details, rows) {
    const { title } = store.albums;
    const albums = [...new Set(rows.map((row) => store.album[row]))].filter((one) => one >= 0).sort((a, b) => store.albums.year[a] - store.albums.year[b]);
    const field = { guest: "artist", composer: "composer", station: "station" }[role] ?? "with";
    const all = make("a", { href: page.asks(store, field, store.names.name[name]) }, qaudio.count(rows.length, store.said.words.recording));
    const some = albums.slice(0, 6).map((one) => make("a", { href: page.albumAddress(store, one) }, title[one]));
    return [details.length > 0 && `${details.join(", ")} · `, all, some.length > 0 && make("span.quiet", {}, " on ", page.commas(some), albums.length > 6 && ` and ${albums.length - 6} more`)];
  }

  /** How much there is in a vault. */
  const holds = (store) => {
    const { count, seconds, words } = store.said;
    return [store.names && qaudio.count(store.centred().length, words.centre), store.albums?.count && qaudio.count(store.albums.count, ALBUMS), qaudio.count(count, words.recording), qaudio.long(seconds)];
  };

  /** What one comes back to: what was begun, what was played lately, what is new. Each as its name, how many there are, and what draws one. */
  function shelves(page, store) {
    if (!store.whole) return [];
    const { centre } = store.said;
    const again = ({ album: one, show, row }) => (show !== undefined ? person(page, store, show) : one === undefined ? song(page, store, row) : album(page, store, one, true));
    const recent = (one) => (centre === "show" ? person(page, store, one) : album(page, store, one, true));
    const [left, lately, fresh] = [store.speech?.begun() ?? [], qaudio.lately(store), qaudio.arrived(store)];
    return [["Go on", left.length, (k) => begun(page, store, left[k])], ["Played lately", lately.length, (k) => again(lately[k])], ["New", fresh.length, (k) => recent(fresh[k])]].filter(([, many]) => many);
  }

  const nothing = (page, store, text) => ({ title: text, blocks: [make("div.nothing", {}, make("p", {}, text), make("a.button", { href: page.address(store, {}) }, "Show everything"))] });

  /** Links that say how a view is sorted. */
  const orders = (page, store, state, all) =>
    make("nav.orders", { "aria-label": "Order" }, all.map(([sort, name]) => make("a", { href: page.address(store, { ...state, sort }), "aria-current": (state.sort ?? "") === sort && "true", "data-hold": `by ${sort}` }, name)));

  // --- views ---

  const views = {
    /** The first page: the dashboard, and in it what one goes on with, or played lately; what is new, and everyone. */
    home(page, store) {
      const everyone = views.centre(page, store, {});
      const top = heading(store.said.title, null, ...holds(store));
      const some = shelves(page, store);
      const first = some[0] && some[0][0] !== "New" ? some.splice(0, 1) : [];
      const drawn = (all) => all.flatMap(([title, many, draw]) => line(page, title, many, draw));
      const [figures, rest] = qaudio.dashboard(page, store);
      return { ...everyone, title: "", blocks: [top, ...figures, ...drawn(first), ...rest, ...drawn(some), make("h2", {}, everyone.title), everyone.blocks.at(-1)] };
    },

    /** Everyone in the centre: artists, or shows. */
    centre(page, store, state) {
      const { centre, words } = store.said;
      const found = state.q ? qaudio.among(store, page.rows(store, state), centre) : Array.from(store.centred(), (place) => ({ place }));
      const title = capital(words.centre[1]);
      const all = tiles(page, found.length, title, (k) => person(page, store, found[k].place, found[k].count));
      return {
        title,
        blocks: [heading(title, null, qaudio.count(found.length, words.centre)), all],
        letters: { count: found.length, of: (k) => qaudio.sort.letter(store.names.sort[found[k].place]), go: (k) => all.jump(k) },
      };
    },

    albums(page, store, state) {
      const { albums, names } = store;
      let order = albums.order;
      if (state.q) {
        const there = new Set(qaudio.among(store, page.rows(store, state), "album").map(({ place }) => place));
        order = order.filter((one) => there.has(one));
      }
      const { by } = qaudio.Store;
      if (state.sort === "title") order = by(order, albums.rank, albums.count);
      const plays = store.told.has("plays") && qaudio.playsOf(store);
      const often = plays && state.sort === "-plays";
      if (often) order = by(order, plays.map((many) => 0xffffff - Math.min(many, 0xffffff)), 0xffffff);
      if (state.sort === "year") order = by(order, albums.year.map((year) => year || 9999), 9999);
      const all = tiles(page, order.length, "Albums", (k) => album(page, store, order[k], true));
      const ways = [["", "By artist"], ["title", "By title"], ["year", "By year"], ...(plays ? [["-plays", "Most played"]] : [])];
      const letters = {
        title: (one) => qaudio.sort.letter(albums.title[one]),
        year: (one) => (albums.year[one] ? `${Math.floor(albums.year[one] / 10)}0` : "…"),
      }[state.sort] ?? ((one) => (albums.of[one] < 0 ? "…" : qaudio.sort.letter(names.sort[albums.of[one]])));
      return {
        title: "Albums",
        blocks: [heading("Albums", null, qaudio.count(order.length, ALBUMS)), orders(page, store, state, ways), all],
        letters: !often && { count: order.length, of: (k) => letters(order[k]), go: (k) => all.jump(k) },
      };
    },

    songs(page, store, state) {
      const title = capital(store.said.words.recording[1]);
      const rows = qaudio.sort.sorted(store, page.rows(store, state), state.sort);
      const list = new qaudio.List(page, store, rows, { columns: store.said.columns, name: title, sort: state.sort ?? "" });
      const of = qaudio.sort.letterOf(store, rows, state.sort);
      const { withColumns } = page;
      if (withColumns) page.columnsOf(store).show(state);
      const three = make("button.button.three", { type: "button", "aria-pressed": String(withColumns), "data-hold": "columns", onclick: () => page.toggleColumns() }, icon("columns"), "Columns");
      const top = [heading(title, null, ...(songs(store, rows) || ["Nothing was found."])), playing(page, store, rows, three)];
      return { title, blocks: [...top, ...(withColumns ? [page.columnsOf(store)] : []), list], letters: of && { count: rows.length, of, go: (k) => list.jump(k) } };
    },

    genres(page, store, state) {
      const rows = page.rows(store, state);
      const found = qaudio.among(store, rows, "genre");
      const place = new Map(found.map(({ value }, k) => [value, k]));
      const sets = store.genres.list.map((some) => some.map((genre) => place.get(genre)).filter((one) => one !== undefined));
      const covers = qaudio.coversOf(store, found.length, rows, (row, put) => sets[store.genre[row]].forEach(put));
      const draw = (k) => tile("", page.asks(store, "genre", found[k].value), mosaic(store, covers[k], found[k].value), found[k].value, qaudio.count(found[k].count, store.said.words.recording));
      const all = tiles(page, found.length, "Genres", draw);
      return { title: "Genres", blocks: [heading("Genres", null, qaudio.count(found.length, ["genre", "genres"])), all], letters: { count: found.length, of: (k) => qaudio.sort.letter(found[k].value), go: (k) => all.jump(k) } };
    },

    decades(page, store, state) {
      const rows = page.rows(store, state);
      const found = qaudio.decades(qaudio.among(store, rows, "year"));
      const place = new Map(found.map(({ years }, k) => [years[0] / 10, k]));
      const covers = qaudio.coversOf(store, found.length, rows, (row, put) => store.date[row] >= 10000 && put(place.get(Math.floor(store.date[row] / 100000))));
      const draw = (k) => tile("", page.asks(store, "year", found[k].years.join("..")), mosaic(store, covers[k], found[k].value), found[k].value, qaudio.count(found[k].count, store.said.words.recording));
      return { title: "Decades", blocks: [heading("Decades", null, qaudio.count(found.length, ["decade", "decades"])), tiles(page, found.length, "Decades", draw)] };
    },

    /** The years on the air, and the shows of each. */
    onAir(page, store, state) {
      const { recording, centre } = store.said.words;
      const found = qaudio.onAir(store, page.rows(store, state));
      const named = (year) => (year ? String(year) : "Without a date");
      const blocks = found.flatMap(({ year, count, shows }) => {
        const asked = year ? `year:${year}` : "missing:year";
        const more = (extra = "") => page.address(store, { q: [state.q, extra, asked].filter(Boolean).join(" ") });
        const draw = (k) => {
          const { place, count: some } = shows[k];
          const name = store.names.name[place];
          return tile("", more(qaudio.query.write([qaudio.query.pair("show", name)])), store.portrait(place), name, qaudio.count(some, recording));
        };
        const [head, some] = line(page, named(year), shows.length, draw, page.address(store, { view: `${store.said.centre}s`, q: [state.q, asked].filter(Boolean).join(" ") }));
        head.id = `year-${year}`;
        return [head, make("p.quiet.beneath", {}, facts(shows.length > 0 && qaudio.count(shows.length, centre), make("a", { href: more() }, qaudio.count(count, recording)))), ...(shows.length ? [some] : [])];
      });
      const go = (k) => document.getElementById(`year-${found[k].year}`)?.scrollIntoView();
      return { title: "Years", blocks: [heading("Years", null, "What was on the air in each"), ...blocks], letters: { all: found.map(({ year }, k) => [year ? String(year) : "…", k]), go } };
    },

    stations(page, store, state) {
      const rows = page.rows(store, state);
      const found = qaudio.among(store, rows, "station");
      const place = new Map(found.map((one, k) => [one.place, k]));
      const covers = qaudio.coversOf(store, found.length, rows, (row, put) => store.who(row, "station").forEach((name) => put(place.get(name))));
      const draw = (k) => tile("", page.asks(store, "station", found[k].value), mosaic(store, covers[k], found[k].value), found[k].value, qaudio.count(found[k].count, store.said.words.recording));
      const none = make("p.nothing", {}, `No ${store.said.words.recording[0]} says which station it was on.`);
      const top = heading("Stations", null, found.length > 0 && qaudio.count(found.length, ["station", "stations"]));
      const all = tiles(page, found.length, "Stations", draw);
      return { title: "Stations", blocks: [top, found.length ? all : none], letters: { count: found.length, of: (k) => qaudio.sort.letter(found[k].value), go: (k) => all.jump(k) } };
    },

    /** What was added in each year, and what of it was played most. */
    years(page, store, state) {
      if (store.said.centre === "show") return views.onAir(page, store, state);
      const found = qaudio.yearsAdded(store, page.rows(store, state));
      const q = (year) => [state.q, `added:${year}`].filter(Boolean).join(" ");
      const known = store.told.has("plays");
      const blocks = found.map(({ year, rows, plays, albums }) => {
        const all = make("a", { href: page.address(store, { q: q(year), sort: known ? "-plays" : undefined }) }, qaudio.count(rows.length, store.said.words.recording));
        const draw = (k) => album(page, store, albums[k].album, played(albums[k].plays) || store.owner(albums[k].album) || "No artist");
        const [head, some] = line(page, String(year), albums.length, draw, page.address(store, { view: "albums", q: q(year), sort: known ? "-plays" : undefined }));
        head.id = `added-${year}`;
        return [head, make("p.quiet.beneath", {}, facts(albums.length > 0 && qaudio.count(albums.length, ALBUMS), all, played(plays))), ...(albums.length ? [some] : [])];
      });
      const told = !known && make("p.nothing", {}, "Apple Music and iTunes know when you added each song, and how often you played it. To have it here: export the library there, then run qaudio history.");
      const top = heading("Years", null, "What was added in each", known && "what you played most comes first");
      const go = (k) => document.getElementById(`added-${found[k].year}`)?.scrollIntoView();
      return { title: "Years", blocks: [top, ...(told ? [told] : []), ...blocks.flat()], letters: { all: found.map(({ year }, k) => [String(year), k]), go } };
    },

    playlists(page, store) {
      const { lists } = store;
      const { all } = lists;
      const said = (list) => [lists.wrong(list) ? "Its search cannot be read" : list.query ? "Up to date by itself" : qaudio.count(lists.rows(list).length, store.said.words.recording), list.own && !store.service && "not saved"].filter(Boolean).join(" · ");
      const draw = (k) => tile("", page.address(store, { playlist: all[k].title }), qaudio.pictureOfList(store, lists, all[k]), all[k].title, said(all[k]));
      const made = make("div.actions", {}, make("button.button", { type: "button", onclick: () => page.makeList(store, {}, true) }, icon("add"), "New playlist"));
      const none = !all.length && make("p.nothing", {}, "There is none yet. One is made here, by dragging songs from a list to the left side, from the menu of any song, or as a file in the folder Playlists.");
      const blocks = [heading("Playlists", null, all.length > 0 && qaudio.count(all.length, ["playlist", "playlists"])), made, ...(none ? [none] : [tiles(page, all.length, "Playlists", draw)])];
      return { title: "Playlists", blocks };
    },

    playlist(page, store, state) {
      const { lists } = store;
      const list = lists.named(state.playlist);
      if (!list) return nothing(page, store, `“${state.playlist}” is not here.`);
      const { title, note, query, own } = list;
      const { service } = store; // with it the vault has them, and there is nothing to save
      const [rows, lost, beneath, wrong] = [lists.rows(list), lists.lost(list), !service && lists.beneath(list), lists.wrong(list)];
      const describe = async () => {
        const said = await qaudio.ask({ title: "About this playlist", fields: [...(beneath || (!own && !service) ? [] : [{ name: "title", label: "Name", value: title, needed: true }]), { name: "note", label: "Note", value: note, long: 3 }], button: "Save" });
        if (said) page.go(store, { playlist: lists.describe(list, said).title });
      };
      const drop = async () => {
        const said = await qaudio.ask({ title: beneath ? `Undo what you changed in “${title}”?` : `Delete “${title}”?`, text: beneath ? "It is then as its file in Playlists says." : service ? "Its file in the folder Playlists is deleted; the songs stay." : "It is only in this browser.", button: beneath ? "Undo" : "Delete" });
        if (!said) return;
        lists.drop(list);
        if (!beneath) page.go(store, { view: "playlists" });
      };
      const save = () => {
        const { name, text } = lists.file(list);
        qaudio.download(name, text);
        page.tell(`Put ${name} into the folder Playlists of this vault, then run: qaudio scan`);
      };
      const menu = [["Name and note …", describe], ...(service ? [] : [[own ? "Save as a file" : "Save a copy as a file", save]]), ...(own || service ? [[beneath ? "Undo the changes …" : "Delete …", drop]] : [])];
      const change = !query && {
        move: (from, to) => (lists.move(list, from, to), page.chooseAgain(to)),
        remove: (places) => (lists.remove(list, places), page.chooseAgain(Math.min(...places))),
      };
      const blocks = [make("header.about", {}, qaudio.pictureOfList(store, lists, list, ".large.square"), make("div", {},
        make("p.quiet", {}, "Playlist"), make("h1", {}, title), note && make("p.note", {}, note),
        make("p.quiet", {}, facts(...(songs(store, rows) || ["Nothing is on it"]), query && !wrong && ["up to date by itself: ", make("a", { href: page.address(store, { q: query }) }, query)])),
        wrong && make("p", { role: "alert" }, "Its search, ", make("code", {}, query), `, cannot be read. ${wrong}${list.file ? ` Correct it in its file, ${list.file}, in the folder Playlists.` : ""}`),
        own && !service && make("p.quiet.unsaved", {}, beneath ? "Changed in this browser only. " : "In this browser only. ", make("button.link", { type: "button", onclick: save }, "Save it as a file"), " for the folder Playlists, to have it everywhere."),
        playing(page, store, rows, { menu })))];
      if (rows.length) blocks.push(new qaudio.List(page, store, rows, { columns: ["place", ...store.said.columns.filter((column) => column !== "track")], name: title, change }));
      const by = ({ title, creator, album, mark }) => (mark ? "A song that was here before" : [title, creator, album].filter(Boolean).join(" · "));
      const line = (one) => make("li", {}, by(one), make("button.gone", { type: "button", "aria-label": `Remove ${by(one)}`, title: "Remove", onclick: () => lists.removeLost(list, one) }, "×"));
      if (lost.length) blocks.push(make("h2", {}, "Not in this vault"), make("ul.lost", {}, lost.map(line)));
      return { title, blocks };
    },

    artist(page, store, state) {
      const said = state[store.said.centre] ?? state.artist;
      const name = store.named(said);
      if (name < 0) return nothing(page, store, `“${said}” is not here.`);
      if (store.said.centre === "show" && store.names.songs[name]) return views.show(page, store, name, state);
      const albums = store.albums.by.of(name);
      const rows = store.whole ? store.of(name) : [];
      const title = store.names.name[name];
      const dated = [...albums].map((one) => store.albums.year[one]).filter(Boolean);
      const span = dated.length && [...new Set([dated[0], dated.at(-1)])].join("–"); // (they stand by their years)
      const genres = qaudio.among(store, rows, "genre").sort((a, b) => b.count - a.count).slice(0, 4);
      const parts = store.whole ? qaudio.partsOf(store, name) : [];
      const kind = rows.length || albums.length || !parts.length ? capital(store.said.words.centre[0]) : qaudio.roleOf(parts[0].role);
      const head = make("header.about", {}, qaudio.withPhoto(page, store, name, store.portrait(name, ".large")), make("div", {},
        make("p.quiet", {}, kind), make("h1", {}, title),
        make("p.quiet", {}, facts(albums.length && qaudio.count(albums.length, ALBUMS), ...(songs(store, rows) || []), span)),
        genres.length > 0 && make("p.quiet", {}, page.commas(genres.map(({ value }) => page.link(store, "genre", value)))),
        qaudio.elsewheres(store, name),
        rows.length > 0 && playing(page, store, rows, { menu: notes(page, store, "names", name) })));
      const blocks = [head, qaudio.about(page, store, "names", name), ...favourites(page, store, rows, ["place", "title", "album", "plays", "length"])];
      if (albums.length) blocks.push(make("h2", {}, "Albums"), tiles(page, albums.length, "Albums", (k) => album(page, store, albums[k])));
      const others = store.whole ? qaudio.alsoOn(store, name) : [];
      if (others.length) blocks.push(make("h2", {}, albums.length ? "Also on" : "On"), tiles(page, others.length, "Also on", (k) => album(page, store, others[k], true)));
      const company = store.whole ? qaudio.company(store, name) : [];
      if (company.length) blocks.push(make("h2", {}, "Played with"), tiles(page, company.length, "Played with", (k) => person(page, store, company[k].place, company[k].count), { lines: 1, least: 110 }));
      if (parts.length) blocks.push(make("h2", {}, "Credits"), credits(parts.map(({ role, details, rows }) => [qaudio.roleOf(role), whole(page, store, name, role, details, rows)])));
      if (rows.length) blocks.push(...views.list(page, store, rows, state, store.said.columns.filter((column) => column !== "show")));
      return { title, blocks };
    },

    /** A show: its episodes by date, a year at a time, and everyone who was on it. */
    show(page, store, name, state = {}, chosen = -1) {
      const title = store.names.name[name];
      const { words, columns } = store.said;
      const rows = store.whole ? qaudio.sort.sorted(store, store.episodes(name), state.sort) : [];
      const years = [...rows].map((row) => Math.floor(store.date[row] / 10000)).filter(Boolean);
      const span = years.length && [...new Set([years.reduce((a, b) => Math.min(a, b)), years.reduce((a, b) => Math.max(a, b))])].join("–");
      const genres = qaudio.among(store, rows, "genre").sort((a, b) => b.count - a.count).slice(0, 4);
      const actions = rows.length ? [store.speech ? goingOn(page, store, rows, notes(page, store, "names", name)) : { element: playing(page, store, rows, { menu: notes(page, store, "names", name) }) }] : [];
      const head = make("header.about", {}, qaudio.withPhoto(page, store, name, store.portrait(name, ".large.square")), make("div", {},
        make("p.quiet", {}, capital(words.centre[0])), make("h1", {}, title),
        make("p.quiet", {}, facts(...(songs(store, rows) || []), span)),
        genres.length > 0 && make("p.quiet", {}, page.commas(genres.map(({ value }) => page.link(store, "genre", value)))),
        qaudio.elsewheres(store, name),
        actions.map(({ element }) => element)));
      const blocks = [head, qaudio.about(page, store, "names", name)];
      const parts = troupe(page, store, rows);
      if (parts.length) blocks.push(make("h2", {}, "Who was on it"), credits(parts));
      let letters;
      if (rows.length) {
        const headings = new Map();
        const starts = []; // [a year, its line]
        if (!state.sort) {
          rows.forEach((row, k) => {
            const year = Math.floor(store.date[row] / 10000);
            if (k && year === Math.floor(store.date[rows[k - 1]] / 10000)) return;
            starts.push([year ? String(year) : "…", k + headings.size]);
            headings.set(k, year ? String(year) : "Without a date");
          });
        }
        const list = new qaudio.List(page, store, rows, { columns: columns.filter((column) => column !== "show"), headings: headings.size > 1 ? headings : undefined, name: capital(words.recording[1]), sort: state.sort ?? "" });
        if (chosen >= 0) list.first = list.lines.indexOf(chosen);
        if (headings.size > 1) letters = { all: starts, go: (line) => list.jump(line) };
        blocks.push(make("h2", {}, capital(words.recording[1])), list);
      }
      return { title, blocks, letters, within: actions.filter(({ marked }) => marked) };
    },

    /** Songs, beneath a heading, in the order that is asked for. */
    list(page, store, rows, state, columns = store.said.columns) {
      const name = capital(store.said.words.recording[1]);
      return [make("h2", {}, name), new qaudio.List(page, store, qaudio.sort.sorted(store, rows, state.sort), { columns, name, sort: state.sort ?? "" })];
    },

    album(page, store, state) {
      const one = store.titled(state.album, state.artist, state.year);
      if (one < 0) return nothing(page, store, `“${state.album}” is not here.`);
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
      const genres = qaudio.among(store, rows, "genre").map(({ value }) => page.link(store, "genre", value));
      const blocks = [make("header.about", {}, qaudio.picture(store.picture(cover[one], "l"), title[one], ".large.square"), make("div", {},
        make("p.quiet", {}, "Album"), make("h1", {}, title[one]), make("p.by", {}, by),
        make("p.quiet", {}, facts(year[one] && page.link(store, "year", String(year[one])), ...genres, ...(songs(store, rows) || []))),
        playing(page, store, rows, { menu: notes(page, store, "albums", one) })))];
      if (rows.length) {
        const list = new qaudio.List(page, store, rows, { columns: ["track", "title", ...(others ? ["artist"] : []), "stars", "plays", "length"], headings, name: title[one], headed: false });
        if (chosen >= 0) list.first = list.lines.indexOf(chosen);
        blocks.push(list);
      }
      const parts = qaudio.partsIn(store, rows).filter(({ role }) => role !== "guest"); // (guests stand beside the titles)
      const place = (row) => `${discs.size > 1 ? `${store.disc[row] || 1}-` : ""}${store.track[row] || store.title(row)}`;
      const on = (all) => all.length < rows.length && ` on ${all.map(place).join(", ")}`;
      const did = ({ name, details, rows: all }) => [page.links(store, [name]), make("span.quiet", {}, details.length > 0 && ` ${details.join(", ")}`, on(all))];
      if (parts.length) blocks.push(make("h2", {}, "Credits"), credits(parts.map(({ role, who }) => [qaudio.roleOf(role), who.map((one) => make("span.who", {}, did(one)))])));
      blocks.push(qaudio.about(page, store, "albums", one));
      return { title: title[one], blocks };
    },

    /** Everything a query finds: who, their albums, and the songs. */
    found(page, store, state) {
      const { centre } = store.said;
      const rows = page.rows(store, state);
      const [title, kind, year] = asked(store, qaudio.query.parse(state.q));
      const top = heading(title, kind, ...(songs(store, rows) || ["Nothing was found."]));
      const blocks = [top];
      const others = page.stores.length > 1 && make("a.button", { href: page.address(null, { q: state.q }) }, "In all vaults");
      if (kind === "Year" || kind === "Decade") blocks.push(years(page, store, year, kind));
      if (!rows.length) return { title, blocks: [...blocks, ...(others ? [make("div.actions", {}, others)] : [])] };
      const keep = make("button.button", { type: "button", title: "Save as a playlist that keeps itself up to date", onclick: () => page.makeList(store, { title: title.replace(/[“”]/g, ""), query: state.q, sort: state.sort }, true) }, icon("add"), "Save");
      blocks.push(playing(page, store, rows, keep, others));
      const most = (one, other) => other.count - one.count;
      const who = qaudio.among(store, rows, centre).sort(most);
      if (who.length > 1 || !store.names.albums[who[0]?.place]) blocks.push(...line(page, capital(store.said.words.centre[1]), who.length, (k) => person(page, store, who[k].place, who[k].count), page.address(store, { view: `${centre}s`, q: state.q })));
      const albums = qaudio.among(store, rows, "album").sort(most);
      if (albums.length) blocks.push(...line(page, "Albums", albums.length, (k) => album(page, store, albums[k].place, true), page.address(store, { view: "albums", q: state.q })));
      return { title, blocks: [...blocks, ...views.list(page, store, rows, state)] };
    },

    /** A lasting link: the recording where it belongs. */
    recording(page, store, state) {
      const row = store.find(state.recording);
      if (row < 0) return nothing(page, store, "This recording is not here.");
      if (store.said.centre === "show" && store.centre[row] >= 0) return views.show(page, store, store.centre[row], {}, row);
      if (store.album[row] >= 0) return views.oneAlbum(page, store, store.album[row], row);
      const list = new qaudio.List(page, store, Uint32Array.of(row), { columns: store.said.columns, name: store.title(row) });
      list.first = 0;
      return { title: store.title(row), blocks: [heading(store.title(row)), list] };
    },
  };

  /** What a query asks for, in words: its title, the kind of thing it is, and its value. */
  function asked(store, parts) {
    const [{ field, values, not }] = parts;
    const one = (name) => parts.find((part) => part.field === name && !part.not && part.values.length === 1)?.values[0];
    if (parts.length === 2 && one("show") && one("year")) return [`${store.names.name[store.named(one("show"))] ?? one("show")}, ${one("year").replace("..", "–")}`, "Show and year"];
    if (field === null && !parts.some((part) => part.field || part.not)) return [`“${parts.flatMap((part) => part.values).join(" ")}”`, "Search"];
    if (parts.length > 1 || not || values.length > 1) return ["Search", null];
    const [value] = values;
    const [, from, to] = /^(\d{3}0)\.\.(\d{3}9)$/.exec(value) ?? [];
    if (field === "year" && Number(to) === Number(from) + 9) return [`${from}s`, "Decade", Number(from)];
    if (field === "year" && /^\d+$/.test(value)) return [value, "Year", Number(value)];
    if (field === "lyrics") return [`“${value}”`, "Lyrics"];
    if (field === "genre") return [store.genres.list.flat().find((one) => qaudio.key(one) === qaudio.key(value)) ?? value, "Genre"];
    if (["artist", "composer", "station", "with"].includes(field)) return [store.names.name[store.named(value)] ?? value, capital(field)];
    return ["Search", null];
  }

  /** The years of a decade, and the decades beside it. */
  function years(page, store, year, kind) {
    const all = qaudio.among(store, store.order, "year");
    const from = Math.floor(year / 10) * 10;
    const link = (one, now) => one && make("a", { href: page.asks(store, "year", one.years?.join("..") ?? one.value), title: qaudio.count(one.count, store.said.words.recording), "aria-current": now && "page" }, one.value);
    const decades = qaudio.decades(all);
    const at = decades.findIndex((one) => one.years[0] === from);
    const within = all.filter((one) => Math.floor(one.value / 10) * 10 === from);
    return make("nav.years", { "aria-label": "Years" }, link(decades[at - 1]), link(decades[at], kind === "Decade"), within.map((one) => link(one, kind === "Year" && Number(one.value) === year)), link(decades[at + 1]));
  }

  const named = ({ centre, words }) => ({ home: views.home, [`${centre}s`]: views.centre, albums: views.albums, [words.recording[1]]: views.songs, genres: views.genres, decades: views.decades, stations: views.stations, years: views.years, playlists: views.playlists, check: qaudio.checking, missing: qaudio.missing });

  /** What stands there when a query cannot be read. */
  function misread(error) {
    if (!(error instanceof qaudio.QueryError)) throw error;
    return { title: "Search", blocks: [heading("Search"), make("div.nothing", { role: "alert" }, make("p", {}, error.message))] };
  }

  /** The view an address asks for, or its first when it asks for none. */
  qaudio.view = (page, store, state) => {
    const view = named(store.said)[state.view];
    if (!store.whole && (state.q || state.recording || state.playlist || [views.songs, views.genres, views.decades, views.stations, views.years, views.playlists].includes(view))) return page.waiting();
    try {
      if (state.q && page.wantsLyrics(store, state.q)) return page.waiting("Reading the words of all songs…");
      if (view) return view(page, store, state);
      if (state.q) return views.found(page, store, state);
    } catch (error) {
      return misread(error);
    }
    if (state.recording) return views.recording(page, store, state);
    if (state.playlist) return views.playlist(page, store, state);
    if (state.album) return views.album(page, store, state);
    if (state.artist || state.show) return views.artist(page, store, state);
    return views.home(page, store);
  };

  Object.assign(qaudio, { facts, heading, holds, orders, shelves, tiles, person, album, asked, misread });

  /** What stands on the left, of what the purpose offers: `[view, its name]`. */
  qaudio.offered = (said) => ["home", ...said.views].filter((view) => named(said)[view]).map((view) => [view, capital(view)]);
})(typeof window === "undefined" ? globalThis : window);
