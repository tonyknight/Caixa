// What some recordings have in common: who made them, their albums, genres, years and kinds, and how
// many have each. The tiles, the columns and the suggestions are made from it.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const ROLES = { artist: [0, 1], composer: [2], show: [3], station: [4], with: [0, 1, 2, 3, 4, 5] }; // (as in `qaudio.ROLES`)

  /** Count things that are numbered: `each(row, put)` says which a recording has. Each is counted once for it. */
  function counted(count, rows, each) {
    const many = new Uint32Array(count);
    const last = new Uint32Array(count); // the row that was counted last for it, from 1
    let row;
    const put = (one) => {
      if (last[one] === row + 1) return;
      last[one] = row + 1;
      many[one]++;
    };
    for (row of rows) each(row, put);
    return many;
  }

  /** Those that are there, in the order of the alphabet, as `{ place, value, count }`. */
  const listed = (many, texts, rank) =>
    Array.from(qaudio.Store.by(Uint32Array.from(many.keys()).filter((one) => many[one]), rank, rank.length), (place) => ({ place, value: texts[place], count: many[place] }));

  /** How many recordings each year has: `of(row)` is a day. */
  function byYear(rows, of) {
    const many = new Uint32Array(10000);
    for (const row of rows) many[Math.floor(of(row) / 10000)]++;
    return Array.from(many, (count, year) => ({ value: String(year), count })).filter((one, year) => year && one.count);
  }

  const kinds = {
    names(store, rows, field) {
      const { parts, partsOf, names } = store;
      const mask = ROLES[field].reduce((all, role) => all | (1 << role), 0);
      const many = counted(names.count, rows, (row, put) => {
        for (let k = partsOf[row]; k < partsOf[row + 1]; k++) if (mask & (1 << (parts[k] & 7))) put(parts[k] >> 3);
      });
      return listed(many, names.name, names.rank);
    },

    album(store, rows) {
      const { albums, album } = store;
      return listed(counted(albums.count, rows, (row, put) => album[row] >= 0 && put(album[row])), albums.title, albums.rank);
    },

    genre(store, rows) {
      const many = new Uint32Array(store.genres.list.length);
      for (const row of rows) many[store.genre[row]]++;
      const found = new Map();
      many.forEach((count, set) => count && store.genres.list[set].forEach((genre) => found.set(genre, (found.get(genre) ?? 0) + count)));
      return [...found].map(([value, count]) => ({ value, count, words: qaudio.words(value) })).sort((a, b) => (a.words < b.words ? -1 : 1));
    },

    format(store, rows) {
      const many = new Uint32Array(store.kinds.list.length);
      for (const row of rows) many[store.kind[row]]++;
      return store.kinds.list.map((value, place) => ({ value, count: many[place] })).filter((one) => one.count).sort((a, b) => b.count - a.count);
    },

    year: (store, rows) => byYear(rows, (row) => store.date[row]),
    added: (store, rows) => byYear(rows, (row) => store.added[row]),
    played: (store, rows) => byYear(rows, (row) => store.last[row] && qaudio.dayOf(store.last[row])),
  };

  /** What there is of a field among these recordings, with how many have each. */
  qaudio.among = (store, rows, field) => (kinds[field] ?? kinds.names)(store, rows, field);

  /** Decades from years: `{ value: "1970s", years: [the first, the last], count }`. */
  qaudio.decades = (years) => {
    const found = new Map();
    for (const { value, count } of years) {
      const first = Math.floor(Number(value) / 10) * 10;
      const one = found.get(first) ?? found.set(first, { value: `${first}s`, years: [first, first + 9], count: 0 }).get(first);
      one.count += count;
    }
    return [...found.values()];
  };

  /** Up to four covers for each of several things: `each(row, put)` as above. For a picture made of them. */
  qaudio.coversOf = (store, count, rows, each) => {
    const covers = Array.from({ length: count }, () => []);
    let cover;
    let left = count; // those that have fewer than four yet
    const put = (one) => {
      if (covers[one].length < 4 && !covers[one].includes(cover) && covers[one].push(cover) === 4) left--;
    };
    for (const row of rows) {
      if (!left) break;
      cover = store.cover(row);
      if (cover) each(row, put);
    }
    return covers;
  };

  /** The albums that came into the vault after its first day, the newest first. */
  qaudio.arrived = (store) => {
    const { albums, added, album, count } = store;
    const day = new Int32Array(albums.count);
    let first = Infinity;
    for (let row = 0; row < count; row++) {
      first = Math.min(first, added[row]);
      if (album[row] >= 0) day[album[row]] = Math.max(day[album[row]], added[row]);
    }
    return Array.from(albums.order).filter((one) => day[one] > first).sort((a, b) => day[b] - day[a]);
  };
})(typeof window === "undefined" ? globalThis : window);
