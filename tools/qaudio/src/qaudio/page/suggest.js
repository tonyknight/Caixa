// What to suggest while a query is typed: who and what is called so, then the query's fields, and the
// values this vault has.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const MOST = 9; // values of one field
  const MATCHES = 4; // artists, and albums
  const SONGS = 5;
  const FEW = 2; // of each kind, from each vault, when all are searched
  const LOOKED = 3000; // songs that are looked at for the best ones
  // What is worth asking of the fields with numbers, and what it means where the number does not say it.
  const SOME = {
    plays: [["0", "never played"], ["1..", "played at all"], ["10.."], ["50.."], ["100.."]],
    stars: [["5"], ["4.."], ["3.."], ["0", "without stars"]],
    heard: [["no"], ["yes"]],
  };
  const VALUES = ["genre", "composer", "station"]; // suggested without their field

  /** The same for all vaults of a library at once: what is found in each, and the fields and values any of them has. */
  class Everywhere {
    constructor(stores) {
      this.stores = stores;
    }

    for(text, at, alone = true) {
      const found = this.stores.filter(({ suggestions }) => suggestions).flatMap((store) => store.suggestions.for(text, at, alone).map((one) => ({ ...one, store })));
      const named = new Map(); // of each kind the best ones of each vault
      const shown = ({ kind, store }) => {
        const key = `${kind} ${store.folder}`;
        named.set(key, (named.get(key) ?? 0) + 1);
        return named.get(key) <= FEW;
      };
      const matches = found.filter((one) => !one.words && !("insert" in one) && shown(one)).map((one) => ({ ...one, about: [one.about, one.store.folder].filter(Boolean).join(" · ") }));
      const words = found.filter((one) => one.everywhere).slice(0, 1);
      const inserts = new Map();
      for (const { store, ...one } of found.filter((each) => "insert" in each)) {
        const there = inserts.get(one.insert);
        if (there) there.count = (there.count ?? 0) + (one.count ?? 0);
        else inserts.set(one.insert, one);
      }
      return [...matches, ...words, ...[...inserts.values()].slice(0, MOST)];
    }
  }

  /** The part of the text being typed: from where to where, its field, and the value so far. */
  function typed(text, at) {
    let from = 0;
    let quoted = false;
    let start = 0; // of the value
    let field = null;
    let not = false;
    for (let k = 0; k <= at; k++) {
      if (k === from) {
        quoted = false;
        not = text[k] === "-";
        const named = /^-?(\p{L}+):/u.exec(text.slice(k, k + 40));
        field = named && k + named[0].length <= at ? qaudio.fold(named[1]) : null;
        start = k + (field ? named[0].length : not ? 1 : 0);
        if (field) k = start;
      }
      if (k >= at) break;
      if (text[k] === "\\" && quoted) k++;
      else if (text[k] === '"') quoted = !quoted;
      else if (!quoted && /\s/.test(text[k])) from = k + 1;
      else if (!quoted && text[k] === "," && field) start = k + 1;
    }
    let to = at;
    while (to < text.length && !/\s/.test(text[to]) && !(field && text[to] === ",")) to++;
    return { from, start, to, field, not, value: text.slice(start, at).replace(/^"|"$/g, "").replace(/\\(.)/g, "$1") };
  }

  class Suggestions {
    constructor(search) {
      Object.assign(this, { search, store: search.store, kept: new Map() });
    }

    /** For the text with the caret at `at`, best first. Each has a `text`, and maybe `about` and `count`,
     * and one of: `name`, `album` or `row`, to be opened or played; `words`, to be looked for; or
     * `insert`, to be put from `from` to `to`. `alone`: there is nothing else in the query. */
    for(text, at, alone = true) {
      const now = typed(text, at);
      const { field, from, start, to, not } = now;
      if (field) {
        const found = this.values(field, now.value).slice(0, MOST);
        return found.map((one) => ({ ...one, from: start, to, insert: `${qaudio.query.writePart(qaudio.query.pair(field, one.value)).slice(field.length + 1)} ` }));
      }
      const wanted = qaudio.fold(now.value);
      const sign = not ? "-" : "";
      const fields = Object.keys(qaudio.FIELDS)
        .filter((name) => name.startsWith(wanted) && this.has(name))
        .map((name) => ({ text: `${name}:`, about: qaudio.FIELDS[name], from, to, insert: `${sign}${name}:` }));
      const plain = plainly(text);
      if (!plain && !qaudio.words(now.value)) return fields;
      const matches = alone && plain ? this.matches(plain) : [];
      const words = plain ? [{ text: `Everything with “${text.trim()}”`, words: true }] : [];
      if (plain && this.beside) words.push({ text: `Everything in all vaults with “${text.trim()}”`, words: true, everywhere: true });
      if (!wanted) return [...matches, ...words]; // (the next word is not begun yet)
      const values = VALUES.flatMap((name) => this.values(name, now.value).slice(0, 2)).map((one) => ({ ...one, from, to, insert: `${qaudio.query.writePart(qaudio.query.pair(one.field, one.value, not))} ` }));
      return [...matches, ...words, ...values, ...fields.slice(0, 2)];
    }

    /** What can be done before the first key: all that the vault has of each field. */
    get work() {
      return Object.keys(qaudio.FIELDS).map((field) => () => this.has(field));
    }

    /** The playlists are others now. */
    forget(field) {
      this.kept.delete(field);
    }

    // --- who and what is called so ---

    /** Artists or shows, albums, playlists and recordings that have all of these words, those that begin with them first. */
    matches(words) {
      const { store } = this;
      const { names, albums, said } = store;
      const phrase = ` ${words.join(" ")}`;
      const has = (text) => words.every((word) => text.includes(` ${word}`));
      const rank = (text) => (text === phrase ? 3 : text.startsWith(phrase) ? 2 : text.includes(phrase) ? 1 : 0);
      const best = (all) => all.sort((a, b) => b.rank - a.rank || b.count - a.count).slice(0, MATCHES);
      const who = [];
      this.search.said("names").forEach((one, name) => {
        if (!has(one.words)) return;
        const count = store.of(name).length; // (nothing for who only wrote it, or for a station)
        const plain = one.words.replace(/^ the /, " ");
        if (count || names.albums[name]) who.push({ name, text: names.name[name], kind: said.centre, rank: Math.max(rank(one.words), rank(plain)), count });
      });
      const which = [];
      this.search.said("albums").forEach((one, album) => {
        const some = words.some((word) => one.words.includes(` ${word}`)); // (the others may be its artist's)
        if (some && has(one.words + qaudio.words(store.owner(album)))) which.push({ album, text: albums.title[album], kind: "album", about: store.owner(album), rank: rank(one.words), count: 0 });
      });
      const lists = this.search.lists?.all.map(({ title }) => ({ list: title, text: title, kind: "playlist", at: qaudio.words(title), count: 0 })) ?? [];
      const called = lists.filter(({ at }) => has(at)).map(({ at, ...one }) => ({ ...one, rank: rank(at) }));
      return [...best(who), ...best(which), ...best(called), ...this.songs(words, phrase)].map(({ rank, count, ...one }) => one);
    }

    songs(words, phrase) {
      const { store, search } = this;
      const plain = (word) => ({ field: null, values: [word], not: false, exact: [false] });
      const titled = words.map((word) => search.part({ field: "title", values: [word], not: false, exact: [false] }));
      const found = [];
      let looked = 0;
      for (const row of search.find(words.map(plain))) {
        const many = titled.reduce((all, bytes) => all + bytes[row], 0);
        if (!many) continue; // (it is only by someone, or on an album, of that name)
        const text = many === words.length ? search.text(row) : "";
        found.push({ row, rank: text === phrase ? 3 : text.startsWith(phrase) ? 2 : many === words.length ? 1 : 0 });
        if (++looked >= LOOKED) break;
      }
      found.sort((a, b) => b.rank - a.rank);
      return found.slice(0, SONGS).map(({ row }) => ({ row, text: store.title(row), kind: store.said.words.recording[0], about: store.who(row, store.said.centre).map((name) => store.names.name[name]).join(", ") }));
    }

    // --- fields and their values ---

    /** Whether the vault has any of a field. */
    has(field) {
      if (typeof this.search[field] !== "function") return false;
      const { told, said } = this.store;
      if (field === "lyrics") return Boolean(said.lyrics?.pieces.length);
      if (field === "heard") return told.has("heard") || said.centre === "show";
      if (["plays", "stars", "played"].includes(field)) return told.has(field === "played" ? "last" : field);
      return ["title", "date", "added", "length", "missing"].includes(field) || this.all(field).length > 0;
    }

    /** The values of a field with a word that begins as typed: those that begin so first, then those
     * that most have. */
    values(field, text) {
      if (!Object.hasOwn(qaudio.FIELDS, field) || !this.has(field)) return [];
      const wanted = qaudio.words(text);
      const found = [];
      for (const one of this.all(field)) {
        const at = wanted ? one.words.indexOf(wanted) : 0;
        if (at >= 0) found.push({ field, text: one.value, value: one.query ?? one.value, count: one.count, ...(one.about && { about: one.about }), first: at === 0 ? 1 : 0 });
      }
      return ["year", "added", "played"].includes(field) || SOME[field] ? found : found.sort((a, b) => b.first - a.first || b.count - a.count);
    }

    all(field) {
      if (!this.kept.has(field)) this.kept.set(field, this.list(field).map((one) => ({ ...one, words: qaudio.words(one.value) })));
      return this.kept.get(field);
    }

    list(field) {
      const { store } = this;
      const rows = store.order;
      if (field === "missing") return qaudio.MISSING.map((value) => ({ value }));
      if (field === "year") {
        const years = qaudio.among(store, rows, "year").reverse();
        const decades = qaudio.decades(years).map(({ value, years, count }) => ({ value, query: years.join(".."), count }));
        return [...decades, ...years];
      }
      if (SOME[field]) {
        const many = (value) => this.search.part({ field, values: [value], not: false, exact: [false] }).reduce((all, one) => all + one, 0);
        return SOME[field].map(([value, about]) => ({ value, about, count: many(value) })).filter(({ count }) => count);
      }
      if (["added", "played"].includes(field)) return qaudio.among(store, rows, field).reverse();
      if (field === "playlist") return this.search.lists?.all.map((list) => ({ value: list.title, count: list.query ? 0 : list.items.length })) ?? [];
      return ["title", "date", "length"].includes(field) ? [] : qaudio.among(store, rows, field);
    }
  }

  /** The words of a text that has nothing but words; null when there is more in it. */
  function plainly(text) {
    try {
      const parts = qaudio.query.parse(text);
      if (parts.some((part) => part.field || part.not || part.exact.includes(true))) return null;
      return parts.length ? qaudio.words(text).trim().split(" ") : null;
    } catch (error) {
      return null;
    }
  }

  Object.assign(qaudio, { Suggestions, Everywhere });
})(typeof window === "undefined" ? globalThis : window);
