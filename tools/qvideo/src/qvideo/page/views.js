// What stands in the middle. Each view is made from the address, and says its title, and its blocks: elements, and tiles
// and stills that draw what is seen; and the letters to jump along. A query, `q`, narrows any view that stands on the left:
// `#view=artists&q=genre:Jazz`. By itself it is a page of everything it finds.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make, icon } = qvideo;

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
    return qvideo.takesPicture(store, name, tile(".person", page.address(store, { artist: names[name] }), store.portrait(name), names[name], qvideo.count(count ?? many[name], store.said.words.video)));
  }

  /** A person, a subject, or a tag nobody has said it of yet. */
  function tagged(page, store, tag, count) {
    const { name, videos: many, stands, kind } = store.tags;
    const person = kind[tag] === qvideo.PERSON;
    return tile(person ? ".person" : "", page.address(store, page.ofTag(store, tag)), qvideo.picture(store.picture(stands.get(tag)), name[tag], person ? "" : ".wide"), name[tag], qvideo.count(count ?? many[tag], store.said.words.video));
  }

  /** Every person or every subject; those a query finds. */
  function everyone(page, store, state, kind, words, looks) {
    const found = state.q ? qvideo.among(store, asksFor(store, state), kind === qvideo.PERSON ? "person" : "subject") : Array.from(store.tagsThatAre(kind), (place) => ({ place }));
    const title = capital(words[1]);
    const all = tiles(page, found.length, title, (k) => tagged(page, store, found[k].place, found[k].count), looks);
    const none = make("p.nothing", {}, kind === qvideo.PERSON ? "No tag here is known to be a person yet." : "No tag here is known to be a subject, such as an event or a place, yet.");
    return {
      title, blocks: [heading(title, null, found.length > 0 && qvideo.count(found.length, words)), found.length ? all : none],
      letters: { count: found.length, of: (k) => qvideo.sort.letter(store.tags.name[found[k].place]), go: (k) => all.jump(k) },
    };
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

  /** Days above their videos, each a link to the day. */
  const byDays = (page, store, rows) => headings(rows, (row) => store.date[row], (day, many) => ({ title: qvideo.day(day), address: page.address(store, { day: qvideo.dayAsText(day) }), said: many > 1 && qvideo.count(many, store.said.words.video) }));

  /** The days of this date in other years, each as a tile. */
  function otherYears(page, store) {
    const today = qvideo.today();
    const days = qvideo.onThisDay(store, today);
    if (!days.length) return [];
    const draw = ({ day, rows }) => {
      const ago = Math.floor(today / 10000) - Math.floor(day / 10000);
      const stills = qvideo.stillsOf(store, 1, rows, (row, put) => put(0))[0];
      return tile("", page.address(store, { day: qvideo.dayAsText(day) }), mosaic(store, stills, String(Math.floor(day / 10000))), String(Math.floor(day / 10000)), `${qvideo.count(ago, YEARS)} ago · ${qvideo.count(rows.length, store.said.words.video)}`);
    };
    return line(page, `${withoutYear(today)} in other years`, days.length, page.address(store, { view: "today" }), (k) => draw(days[k]), WIDE);
  }
  /** `4 July` */
  const withoutYear = (day) => qvideo.day(day % 10000);

  /** One line of tiles or stills beneath a heading, and a link to all of them where there are more. */
  function line(page, title, count, address, draw, looks, many = count) {
    const all = address && make("a.all", { href: address, "aria-label": `All ${title.toLowerCase()}` }, `All ${qvideo.number(many)}`);
    return [make("h2.with", {}, title, all), tiles(page, count, title, draw, { lines: 1, all, ...looks })];
  }
  const shelf = (page, store, title, rows) => (rows.length ? [make("h2", {}, title), new qvideo.Grid(page, store, rows, { name: title, lines: 1 })] : []);

  /** Something with a picture made of up to four stills. */
  const mosaic = (store, stills, name) =>
    stills.length < 4 ? qvideo.picture(store.picture(stills[0]), name, ".wide") : make("span.picture.wide.mosaic", {}, stills.map((still) => make("img", { src: store.picture(still), alt: "", loading: "lazy", decoding: "async" })));

  /** A playlist's picture: the first stills on it. */
  const pictureOfList = (store, list, more) => {
    const picture = mosaic(store, qvideo.stillsOf(store, 1, store.lists.rows(list), (row, put) => put(0))[0], list.title);
    if (more) picture.classList.add(more);
    return picture;
  };

  /** Links that say how a view is sorted. */
  const orders = (page, store, state) => {
    const [plays, stars] = [store.told.has("plays"), store.told.has("stars")];
    const first = store.byDay ? [["", "By day"], ["-date", "Latest first"]] : [["", "By artist"], ["title", "By title"], ["-year", "Newest first"], ["year", "Oldest first"]];
    const ways = [...first, ["-added", "Lately added"], ...(plays ? [["-plays", "Most watched"]] : []), ...(stars ? [["-stars", "Most stars"]] : []), ["-length", "Longest"]];
    return make("nav.orders", { "aria-label": "Order" }, ways.map(([sort, name]) => make("a", { href: page.address(store, { ...state, vault: undefined, sort }), "aria-current": (state.sort ?? "") === sort && "true", "data-hold": `by ${sort}` }, name)));
  };

  /** Buttons that play all of something. `more`: other buttons; `menu`: what else can be done, for the menu. */
  const playing = (page, store, rows, { more, menu } = {}) => {
    const button = (name, label, act) => make(`button.button.${name}`, { type: "button", onclick: act, disabled: !rows.length }, icon(name), label);
    return make("div.actions", {}, button("play", "Play", () => page.play(store, rows, undefined, false)), button("shuffle", "Shuffle", () => page.play(store, rows, undefined, true)), more, others(page, store, rows, { more: menu }));
  };
  const others = (page, store, rows, more) => make("button.round", { type: "button", "aria-label": "More", title: "More", "aria-haspopup": "menu", onclick: (event) => page.menuFor(store, rows, event.currentTarget, more) }, icon("more"));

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

  /** What there is in a vault: `12 artists · 600 videos · 2 h` */
  const holds = (store) => {
    const { count, seconds, words } = store.said;
    return [!store.byDay && store.names && qvideo.count(store.artists().length, words.centre), qvideo.count(count, words.video), qvideo.long(seconds)];
  };
  /** The artists of some videos, those of the most first; none at home. */
  const artistsIn = (store, rows) => (store.byDay ? [] : qvideo.among(store, rows, "artist").sort((one, other) => other.count - one.count));

  const views = {
    /** The first page: what there is, what one goes on with or watched lately, what is new, and everyone. At home the last
     * years come before the rest, as a line. */
    home(page, store) {
      const everyone = store.byDay ? views.years(page, store, {}) : views.artists(page, store, {});
      const top = heading(store.said.title, null, ...holds(store));
      const [figures, rest] = qvideo.dashboard(page, store);
      const [begun, lately, most, fresh] = store.whole ? [qvideo.begun(store), qvideo.lately(store), qvideo.most(store, 20), qvideo.arrived(store)] : [[], [], [], []];
      const [before, after] = [[...shelf(page, store, "Go on", begun), ...shelf(page, store, "Watched lately", lately)], [...rest, ...(most.length >= 5 ? shelf(page, store, "Watched most", most) : []), ...shelf(page, store, "New", fresh)]];
      if (store.byDay && store.whole) {
        const all = store.said.years.toReversed();
        return { title: "", blocks: [top, ...figures, ...before, ...otherYears(page, store), ...line(page, "Years", all.length, page.address(store, { view: "years" }), (k) => year(page, store, all[k]), WIDE, all.filter(([one]) => one).length), ...after] };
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

    people: (page, store, state) => everyone(page, store, state, qvideo.PERSON, ["person", "people"]),
    subjects: (page, store, state) => everyone(page, store, state, qvideo.SUBJECT, ["subject", "subjects"], WIDE),

    /** A person, a subject, or a tag nobody has said it of yet: their videos by year. */
    tag(page, store, state) {
      const name = state.person ?? state.subject ?? state.tag;
      const tag = store.byDay ? store.tagNamed(name) : -1;
      if (tag < 0) return nothing(page, store, `“${name}” is not here.`);
      const { name: names, kind, links, stands, others } = store.tags;
      const [title, person] = [names[tag], kind[tag] === qvideo.PERSON];
      const rows = store.withTag.of(tag);
      const years = headings(rows, (row) => yearOf(store, row), (year, many) => ({ year, title: String(year || "Without a date"), address: page.address(store, year ? { year } : { view: "undated" }), said: qvideo.count(many, store.said.words.video) }));
      const known = years.filter(({ year }) => year);
      const grid = new qvideo.Grid(page, store, rows, { name: "Videos", headings: years, within: tag });
      return {
        title,
        blocks: [make("header.about", {}, qvideo.picture(store.picture(stands.get(tag), "l"), title, person ? ".large" : ".wide.still-of"), make("div", {},
          make("p.quiet", {}, ["Tag", "Person", "Subject"][kind[tag]]), make("h1", {}, title),
          others.has(tag) && make("p.quiet", {}, `Also ${others.get(tag).join(", ")}`),
          make("p.quiet", {}, facts(...videos(store, rows), known.length && [...new Set([known[0].year, known.at(-1).year])].join("–"))),
          kind[tag] === qvideo.NOT_SAID && make("p.quiet", {}, "Is it a person, or something else? Nobody has said it yet. ", page.link(store, { view: "questions" }, "What needs an answer")),
          store.service && (kind[tag] === qvideo.NOT_SAID ? qvideo.answers(page, store, tag) : make("p.quiet", {}, make("button.link", { type: "button", "data-hold": "part", onclick: ({ currentTarget }) => qvideo.choosePart(page, store, tag, currentTarget) }, person ? "Not a person, or another name …" : "Not a subject, or another name …"))),
          qvideo.elsewheres(store, links.get(tag), title),
          playing(page, store, rows))), grid],
        letters: rows.length > 20 && { kind: "year", all: known.map(({ year, at }) => [String(year), at]), go: (at) => grid.jump(at) },
      };
    },

    /** What only the owner can say: who or what a tag is, and when something was. */
    questions(page, store) {
      const { tags, undated, many } = qvideo.questions(store);
      const title = "What needs an answer";
      if (!many) return { title, blocks: [heading(title), make("p.nothing", {}, "Nothing now: every tag has its answer, and every video a date.")] };
      const blocks = [heading(title, null, tags.length > 0 && qvideo.count(tags.length, ["tag", "tags"]), undated.length > 0 && `${qvideo.count(undated.length, store.said.words.video)} without a date`)];
      if (tags.length) {
        blocks.push(make("h2", {}, "Who or what is it?"), make("p.note", {}, "A person, or something else, such as a place or an event? ", store.service ? "The vault keeps the answer, and it counts for every video." : ["To say it: ", make("code", {}, qvideo.command(store, "tags"))]));
        const one = (k) => (store.service ? make("div", {}, tagged(page, store, tags[k]), qvideo.answers(page, store, tags[k])) : tagged(page, store, tags[k]));
        blocks.push(tiles(page, tags.length, "Who or what is it?", one, { ...WIDE, beneath: store.service ? 44 : 0 }));
      }
      if (undated.length) {
        blocks.push(make("h2", {}, "Without a date"), make("p.note", {}, "Put the date in front of the name of the file, as far as you know it: ", make("code", {}, "(2004-07-04)"), ", ", make("code", {}, "(2004-07)"), " or ", make("code", {}, "(2004)"), ". Then: ", make("code", {}, qvideo.command(store, "scan"))));
        blocks.push(new qvideo.Grid(page, store, undated, { name: "Without a date" }));
      }
      return { title, blocks };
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
      const title = store.names.name[name];
      const [own, guest] = qvideo.worksOf(store, name);
      const rows = Uint32Array.from([...own, ...guest]); // what is played, wherever one begins
      const years = [...new Set(Array.from(rows, (row) => yearOf(store, row)))].filter(Boolean).sort((a, b) => a - b);
      const genres = qvideo.among(store, rows, "genre").sort((a, b) => b.count - a.count).slice(0, 4);
      const head = make("header.about", {}, qvideo.withPicture(page, store, name, store.portrait(name, ".large")), make("div", {},
        make("p.quiet", {}, capital(store.said.words.centre[0])), make("h1", {}, title),
        make("p.quiet", {}, facts(...videos(store, rows), years.length && [...new Set([years[0], years.at(-1)])].join("–"))),
        genres.length > 0 && make("p.quiet", {}, page.commas(genres.map(({ value }) => page.genreLink(store, value)))),
        qvideo.elsewheres(store, store.names.links.get(name), title),
        playing(page, store, rows)));
      const some = (name, these, from, within) => these.length > 0 && new qvideo.Grid(page, store, these, { name, all: rows, from, within, headings: byYears(store, these) });
      return {
        title,
        blocks: [head, qvideo.about(page, store, name), some("Videos", own, 0, "artist"), ...(guest.length ? [make("h2", {}, own.length ? "As a guest" : "Guest on"), some("As a guest", guest, own.length)] : [])].filter(Boolean),
      };
    },

    /** A year: its days, one beneath another. */
    year(page, store, state) {
      const rows = store.byDay ? store.between(Number(state.year) * 10000, Number(state.year) * 10000 + 9999) : store.order.filter((row) => yearOf(store, row) === Number(state.year));
      if (!rows.length) return nothing(page, store, `There is nothing from ${state.year}.`);
      const days = store.byDay ? byDays(page, store, rows) : [];
      const grid = new qvideo.Grid(page, store, rows, { name: state.year, headings: days, within: "day" });
      const months = headings(rows, (row) => Math.floor(store.date[row] / 100) % 100, (month) => ({ month })).filter(({ month }) => month);
      return {
        title: state.year,
        blocks: [heading(state.year, "Year", ...videos(store, rows)), playing(page, store, rows), grid],
        letters: store.byDay && rows.length > 20 && { kind: "month", all: months.map(({ month, at }) => [qvideo.MONTHS[month - 1].slice(0, 3), at, qvideo.MONTHS[month - 1]]), go: (at) => grid.jump(at) },
      };
    },

    day(page, store, state) {
      const [year, month = 0, day = 0] = state.day.split("-").map(Number);
      const from = year * 10000 + month * 100 + day;
      const rows = store.byDay ? store.between(from, from) : store.order.subarray(0, 0);
      const title = qvideo.day(from);
      if (!rows.length) return nothing(page, store, `There is nothing from ${title}.`);
      return { title, blocks: [heading(title, null, ...videos(store, rows)), playing(page, store, rows), new qvideo.Grid(page, store, rows, { name: title, within: "day" })] };
    },

    /** The days of this date in other years, with their videos. */
    today(page, store) {
      const today = qvideo.today();
      const title = withoutYear(today);
      const days = store.byDay ? qvideo.onThisDay(store, today) : [];
      if (!days.length) return nothing(page, store, `There is nothing from ${title} in other years.`);
      const rows = Uint32Array.from(days.flatMap(({ rows }) => [...rows]));
      return { title, blocks: [heading(title, "In other years", ...videos(store, rows)), playing(page, store, rows), new qvideo.Grid(page, store, rows, { name: title, headings: byDays(page, store, rows), within: "day" })] };
    },

    playlists(page, store) {
      const { lists } = store;
      const { all } = lists;
      const said = (list) => [lists.wrong(list) ? "Its search cannot be read" : list.query ? "Up to date by itself" : qvideo.count(lists.rows(list).length, store.said.words.video), list.own && !store.service && "not saved"].filter(Boolean).join(" · ");
      const draw = (k) => tile("", page.address(store, { playlist: all[k].title }), pictureOfList(store, all[k]), all[k].title, said(all[k]));
      const made = make("div.actions", {}, make("button.button", { type: "button", onclick: () => page.makeList(store, {}, true) }, icon("add"), "New playlist"));
      const none = !all.length && make("p.nothing", {}, "There is none yet. One is made here, by dragging videos to the left side, from the menu of any video, or as a file in the folder Playlists.");
      return { title: "Playlists", blocks: [heading("Playlists", null, all.length > 0 && qvideo.count(all.length, ["playlist", "playlists"])), made, none || tiles(page, all.length, "Playlists", draw, WIDE)] };
    },

    /** A playlist: its videos in their order, and what is on it and not in the vault. */
    playlist(page, store, state) {
      const { lists } = store;
      const list = lists.named(state.playlist);
      if (!list) return nothing(page, store, `“${state.playlist}” is not here.`);
      const { title, note, query, own } = list;
      const { service } = store; // with it the vault has them, and there is nothing to save
      const [rows, lost, beneath, wrong] = [lists.rows(list), lists.lost(list), !service && lists.beneath(list), lists.wrong(list)];
      const describe = async () => {
        const said = await qvideo.ask({ title: "About this playlist", fields: [...(beneath || (!own && !service) ? [] : [{ name: "title", label: "Name", value: title, needed: true }]), { name: "note", label: "Note", value: note, long: 3 }], button: "Save" });
        if (said) page.go(store, { playlist: lists.describe(list, said).title });
      };
      const drop = async () => {
        const said = await qvideo.ask({ title: beneath ? `Undo what you changed in “${title}”?` : `Delete “${title}”?`, text: beneath ? "It is then as its file in Playlists says." : service ? "Its file in the folder Playlists is deleted; the videos stay." : "It is only in this browser.", button: beneath ? "Undo" : "Delete" });
        if (!said) return;
        lists.drop(list);
        if (!beneath) page.go(store, { view: "playlists" });
      };
      const save = () => {
        const { name, text } = lists.file(list);
        qvideo.download(name, text);
        page.tell(`Put ${name} into the folder Playlists of this vault, then run: qvideo scan`);
      };
      const menu = [["Name and note …", describe], ...(service ? [] : [[own ? "Save as a file" : "Save a copy as a file", save]]), ...(own || service ? [[beneath ? "Undo the changes …" : "Delete …", drop]] : [])];
      const change = !query && {
        move: (from, to) => (lists.move(list, from, to), page.chooseAgain(to)),
        take: (at) => (lists.remove(list, [at]), page.chooseAgain(at)),
      };
      const blocks = [make("header.about", {}, pictureOfList(store, list, "still-of"), make("div", {},
        make("p.quiet", {}, "Playlist"), make("h1", {}, title), note && make("p.note", {}, note),
        make("p.quiet", {}, facts(...(videos(store, rows) || ["Nothing is on it"]), query && !wrong && ["up to date by itself: ", make("a", { href: page.address(store, { q: query }) }, query)])),
        wrong && make("p", { role: "alert" }, "Its search, ", make("code", {}, query), `, cannot be read. ${wrong}${list.file ? ` Correct it in its file, ${list.file}, in the folder Playlists.` : ""}`),
        own && !service && make("p.quiet.unsaved", {}, beneath ? "Changed in this browser only. " : "In this browser only. ", make("button.link", { type: "button", onclick: save }, "Save it as a file"), " for the folder Playlists, to have it everywhere."),
        playing(page, store, rows, { menu })))];
      if (rows.length) blocks.push(new qvideo.Lines(page, store, rows, { name: title, change }));
      const by = ({ title, creator, mark }) => (mark ? "A video that was here before" : [title, creator].filter(Boolean).join(" · "));
      const line = (one) => make("li", {}, by(one), make("button.gone", { type: "button", "aria-label": `Take off ${by(one)}`, title: "Take off", onclick: () => lists.removeLost(list, one) }, "×"));
      if (lost.length) blocks.push(make("h2", {}, "Not in this vault"), make("ul.lost", {}, lost.map(line)));
      return { title, blocks };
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
      const elsewhere = page.stores.length > 1 && make("a.button", { href: page.address(null, { q: state.q }) }, "In all vaults");
      if (!rows.length) return { title, blocks: [top, make("div.actions", {}, elsewhere)] };
      const save = make("button.button", { type: "button", title: "Save this search as a playlist", onclick: () => page.makeList(store, { query: state.q, sort: state.sort, title: title === "Search" ? "New playlist" : title.replace(/^“(.*)”$/, "$1") }, true) }, icon("add"), "Playlist");
      const actions = playing(page, store, qvideo.sort.sorted(store, rows, state.sort), { more: [save, elsewhere] });
      const who = artistsIn(store, rows);
      const everyone = who.length > 1 ? line(page, "Artists", who.length, page.address(store, { view: "artists", q: state.q }), (k) => artist(page, store, who[k].place, who[k].count)) : [];
      const { blocks, letters } = sorted(page, store, rows, state, "What was found");
      return { title, blocks: [top, actions, ...everyone, ...(everyone.length ? [make("h2", {}, capital(store.said.words.video[1]))] : []), ...blocks], letters };
    },

    /** One video, beneath the screen on which it is watched: what it is, and what goes with it. */
    video(page, store, state) {
      const row = store.find(state.video);
      if (row < 0) return nothing(page, store, "This video is not here.");
      const [name] = qvideo.said(store, row);
      const rows = qvideo.company(store, row);
      const day = store.date[row];
      const [artist] = store.byDay ? [] : store.who(row, "artist");
      const beside = store.byDay ? (day ? `More of ${qvideo.day(day)}` : "More without a date") : `More by ${store.names.name[artist]}`;
      const top = make("header.top.watched", {}, make("div", {}, make("h1", {}, name), make("p.quiet", {}, facts(...known(page, store, row)))), others(page, store, [row]));
      top.firstChild.append(...[qvideo.rating(page, store, row)].filter(Boolean));
      return { title: name, watched: row, blocks: [top, ...(rows.length > 1 ? [make("h2", {}, beside), new qvideo.Grid(page, store, rows, { name: beside, within: store.byDay ? "day" : "artist" })] : [])] };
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

  /** What is known of a video, each with a link to what shares it. */
  function known(page, store, row) {
    const [day, clock, note] = [store.date[row], qvideo.clock(store.time[row]), store.notes.get(row)];
    const year = Math.floor(day / 10000);
    const some = (all) => all.length > 0 && page.commas(all);
    if (store.byDay) return [some(store.tagsOf(row).map((tag) => page.tagLink(store, tag))), day > 0 && page.link(store, day % 100 ? { day: qvideo.dayAsText(day) } : { year }, qvideo.day(day)), clock];
    const guests = store.who(row, "guest");
    return [
      some(store.who(row, "artist").map((name) => page.artistLink(store, name))), guests.length > 0 && ["with ", ...some(guests.map((name) => page.artistLink(store, name)))],
      year > 0 && make("a", { href: page.asks(store, "year", String(year)) }, String(year)), note, some(store.genres.list[store.genre[row]].map((genre) => page.genreLink(store, genre))),
    ];
  }

  /** Years above the videos of someone who has many of each; `rows` are in the order of the years. */
  function byYears(store, rows) {
    const all = headings(rows, (row) => yearOf(store, row), (year, many) => ({ title: String(year || "Without a year"), said: qvideo.count(many, store.said.words.video) }));
    return all.length > 1 && rows.length / all.length >= 3 ? all : [];
  }

  /** The videos of an artist, and those they are a guest on, both by year and title; those without a year last. */
  qvideo.worksOf = (store, name) => {
    const [own, guest] = [[], []];
    for (const row of store.byName.of(name)) (store.who(row, "artist").includes(name) ? own : guest).push(row);
    const key = (row) => [yearOf(store, row) || 9999, store.text(row)];
    return [own, guest].map((rows) => {
      const keys = new Map(rows.map((row) => [row, key(row)]));
      return Uint32Array.from(rows.sort((a, b) => keys.get(a)[0] - keys.get(b)[0] || (keys.get(a)[1] < keys.get(b)[1] ? -1 : 1)));
    });
  };

  /** What goes with a video, and it itself: all of its day, or of its artist. */
  qvideo.company = (store, row) => {
    if (store.byDay) return store.between(store.date[row], store.date[row]);
    if (store.centre[row] < 0) return Uint32Array.of(row);
    const [own, guest] = qvideo.worksOf(store, store.centre[row]);
    return Uint32Array.from([...own, ...guest]);
  };

  /** 20040704 as `2004-07-04`, as far as it is known. */
  qvideo.dayAsText = (day) => {
    const [year, month, date] = [Math.floor(day / 10000), Math.floor(day / 100) % 100, day % 100];
    return [year, month, date].filter(Boolean).map((part) => String(part).padStart(2, "0")).join("-");
  };

  Object.assign(qvideo, { heading, asked });
  qvideo.holds = (store) => facts(...holds(store));

  /** One line that says the most of a vault, as `[title, block]`: what one goes on with, watched lately, or is new; else everyone, or
   * the years. `named(title)`: what a screen reader calls it. */
  qvideo.first = (page, store, named) => {
    const [title, rows] = [["Go on", qvideo.begun(store)], ["Watched lately", qvideo.lately(store)], ["New", qvideo.arrived(store)]].find(([, rows]) => rows.length) ?? [];
    if (title) return [title, new qvideo.Grid(page, store, rows, { name: named(title), lines: 1 })];
    if (!store.byDay) return ["Artists", tiles(page, store.artists().length, named("Artists"), (k) => artist(page, store, store.artists()[k]), { lines: 1 })];
    const all = store.said.years.toReversed();
    return ["Years", tiles(page, all.length, named("Years"), (k) => year(page, store, all[k]), { lines: 1, ...WIDE })];
  };

  /** A line of the artists some videos are by, when there are several. */
  qvideo.whoIn = (page, store, rows, named) => {
    const who = artistsIn(store, rows);
    return who.length > 1 ? [tiles(page, who.length, named("Artists"), (k) => artist(page, store, who[k].place, who[k].count), { lines: 1 })] : [];
  };

  /** Do what makes a view of a query; one that cannot be read is told of. */
  qvideo.reading = (view) => {
    try {
      return view();
    } catch (error) {
      if (!(error instanceof qvideo.QueryError)) throw error;
      return { title: "Search", blocks: [heading("Search"), make("div.nothing", { role: "alert" }, make("p", {}, error.message))] };
    }
  };

  /** The views a vault offers on the left, by the names in its `purpose.yaml`, as far as this page has them. */
  qvideo.offered = (said) => [["home", "Home"], ...said.views.filter((view) => views[view]).map((view) => [view, capital(view)])];

  /** What an address shows of a vault. */
  qvideo.view = (page, store, state) => {
    const one = ["video", "artist", "person", "subject", "tag", "day", "year", "playlist"].find((one) => state[one]);
    const kind = one ? (["person", "subject"].includes(one) ? "tag" : one) : views[state.view] ? state.view : state.q ? "found" : "home";
    if (!store.whole && (state.q || !["home", "artists", "years"].includes(kind))) return page.waiting();
    return qvideo.reading(() => views[kind](page, store, state));
  };
})(typeof window === "undefined" ? globalThis : window);
