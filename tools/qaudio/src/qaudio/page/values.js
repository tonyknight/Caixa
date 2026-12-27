// What some recordings have in common: who made them, their albums, genres, years and kinds, and how
// many have each. The tiles, the columns and the suggestions are made from it.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const ROLES = { artist: [0, 1], composer: [2], show: [3], station: [4], with: [0, 1, 2, 3, 4, 5] }; // (as in `qaudio.ROLES`)

  /** Count things that are numbered: `each(row, put)` says which a recording has. Each is counted once for it, or as often as
   * `weight` says. */
  function counted(count, rows, each, weight) {
    const many = new Uint32Array(count);
    const last = new Uint32Array(count); // the row that was counted last for it, from 1
    let row;
    const put = (one) => {
      if (last[one] === row + 1) return;
      last[one] = row + 1;
      many[one] += weight ? weight[row] : 1;
    };
    for (row of rows) each(row, put);
    return many;
  }

  /** Those that are there, in the order of the alphabet, as `{ place, value, count }`. */
  const listed = (many, texts, rank) =>
    Array.from(qaudio.Store.by(Uint32Array.from(many.keys()).filter((one) => many[one]), rank, rank.length), (place) => ({ place, value: texts[place], count: many[place] }));

  /** How many recordings each year has: `days` has a day for each, as 19420617, or 0. */
  function byYear(rows, days) {
    const many = new Uint32Array(10000);
    for (const row of rows) many[Math.floor(days[row] / 10000)]++;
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

    year: (store, rows) => byYear(rows, store.date),
    added: (store, rows) => byYear(rows, store.added),
    played(store, rows) {
      const begins = Array.from({ length: 200 }, (_, k) => qaudio.dawn((2000 + k) * 10000 + 101));
      const year = (minute) => {
        let k = Math.floor(minute / 525960); // (a year has so many minutes; it is that one, or the next)
        if (begins[k + 1] <= minute) k++;
        else if (begins[k] > minute) k--;
        return (2000 + k) * 10000;
      };
      return byYear(rows, Int32Array.from(store.last, (at) => at && year(at)));
    },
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

  /** How many there are of what a view shows, by the view's name, as it stands on the left. */
  qaudio.howMany = (store) => {
    const { said, order } = store;
    const many = (field) => qaudio.among(store, order, field).length;
    const each = {
      [`${said.centre}s`]: () => store.centred().length, albums: () => store.albums.count, [said.words.recording[1]]: () => store.count, genres: () => many("genre"),
      decades: () => qaudio.decades(qaudio.among(store, order, "year")).length, years: () => many(said.centre === "show" ? "year" : "added"), stations: () => many("station"), playlists: () => store.lists.all.length,
    };
    return Object.fromEntries(said.views.filter((view) => each[view]).map((view) => [view, each[view]()]));
  };

  /** The years for a chart: a bar for each, or for ten or a hundred of them where they are far apart; and ten bars, which have a
   * name, after ten. Nothing for fewer than three years. `{ step, most, groups: [{ name, years, count, bars }] }`, a bar as a group. */
  qaudio.spread = (years) => {
    if (years.length < 3) return null;
    const [first, last] = [Number(years[0].value), Number(years.at(-1).value)];
    const step = last - first < 150 ? 1 : last - first < 1500 ? 10 : 100;
    const part = (from, wide) => ({ name: wide === 1 ? String(from) : `${from}s`, years: [from, from + wide - 1], count: 0 });
    const begin = Math.floor(first / step / 10) * step * 10;
    const groups = Array.from({ length: Math.floor((last - begin) / step / 10) + 1 }, (_, k) => {
      const from = begin + k * step * 10;
      return { ...part(from, step * 10), bars: Array.from({ length: 10 }, (_, n) => part(from + n * step, step)) };
    });
    for (const { value, count } of years) {
      const at = Math.floor((Number(value) - begin) / step);
      const group = groups[Math.floor(at / 10)];
      group.count += count;
      group.bars[at % 10].count += count;
    }
    return { step, most: Math.max(...groups.flatMap(({ bars }) => bars.map(({ count }) => count))), groups };
  };

  /** Those with the most: of who made something (not of guests), of shows and stations, albums or genres. `by`: how often they were
   * played, where enough of them were to say it, else how many recordings they have. `all`: how many there are. */
  qaudio.top = (store, field, most = 10) => {
    const { parts, partsOf, names, albums, album, genres, genre, plays, order, told } = store;
    const role = ROLES[field]?.[0];
    let [texts, each] = [names.name, (row, put) => {
      for (let k = partsOf[row]; k < partsOf[row + 1]; k++) if ((parts[k] & 7) === role) put(parts[k] >> 3);
    }];
    if (field === "album") [texts, each] = [albums.title, (row, put) => album[row] >= 0 && put(album[row])];
    if (field === "genre") {
      texts = [...new Set(genres.list.flat())];
      const place = new Map(texts.map((text, k) => [text, k]));
      const sets = genres.list.map((some) => some.map((one) => place.get(one)));
      each = (row, put) => sets[genre[row]].forEach(put);
    }
    const count = counted(texts.length, order, each);
    const there = Array.from(count.keys()).filter((one) => count[one]);
    const often = told.has("plays") && counted(texts.length, order, each, plays);
    const by = often && there.filter((one) => often[one]).length >= Math.min(most, there.length) ? "plays" : "count";
    const many = by === "plays" ? often : count;
    const rank = field === "genre" ? texts.map((text) => qaudio.words(text)) : field === "album" ? albums.rank : names.rank;
    there.sort((a, b) => many[b] - many[a] || count[b] - count[a] || (rank[a] < rank[b] ? -1 : 1));
    return { by, all: there.length, top: there.slice(0, most).map((place) => ({ place, value: texts[place], many: many[place] })) };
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

  /** The recordings by the year they were added, the newest year first: `{ year, rows, plays, albums }`, the albums as
   * `{ album, count, plays }`, those that were played most first. */
  qaudio.yearsAdded = (store, rows) => {
    const years = new Map();
    for (const row of rows) {
      const year = Math.floor(store.added[row] / 10000);
      const one = years.get(year) ?? years.set(year, { year, rows: [], plays: 0, albums: new Map() }).get(year);
      one.rows.push(row);
      one.plays += store.plays[row];
      const album = store.album[row];
      if (album < 0) continue;
      const its = one.albums.get(album) ?? one.albums.set(album, { album, count: 0, plays: 0 }).get(album);
      its.count++;
      its.plays += store.plays[row];
    }
    return [...years.values()].sort((a, b) => b.year - a.year).map((one) => ({ ...one, albums: [...one.albums.values()].sort((a, b) => b.plays - a.plays || b.count - a.count) }));
  };

  /** The episodes by the year they were on the air: `{ year, count, shows }`, the shows as `{ place, count }`, by name; those
   * without a date last, as year 0. */
  qaudio.onAir = (store, rows) => {
    const years = new Map();
    for (const row of rows) {
      const year = Math.floor(store.date[row] / 10000);
      const one = years.get(year) ?? years.set(year, { year, count: 0, shows: new Map() }).get(year);
      one.count++;
      if (store.centre[row] >= 0) one.shows.set(store.centre[row], (one.shows.get(store.centre[row]) ?? 0) + 1);
    }
    const { rank } = store.names;
    return [...years.values()]
      .sort((a, b) => (a.year || Infinity) - (b.year || Infinity))
      .map((one) => ({ ...one, shows: [...one.shows].map(([place, count]) => ({ place, count })).sort((a, b) => rank[a.place] - rank[b.place]) }));
  };

  /** How often each album was played. */
  qaudio.playsOf = (store) => {
    const plays = new Uint32Array(store.albums.count);
    for (let row = 0; row < store.count; row++) if (store.album[row] >= 0) plays[store.album[row]] += store.plays[row];
    return plays;
  };

  /** The recordings that were played most, at most so many. */
  qaudio.most = (store, rows, many) => Uint32Array.from(Array.from(rows).filter((row) => store.plays[row]).sort((a, b) => store.plays[b] - store.plays[a]).slice(0, many));

  /** What was played lately, the latest first: `{ album }`, or `{ row }` for a recording without one; of episodes `{ show }`. */
  qaudio.lately = (store, many = 40) => {
    const { last } = store;
    const [kind, count, album] = store.said.centre === "show" ? ["show", store.names.count, store.centre] : ["album", store.albums.count, store.album];
    const latest = new Uint32Array(count);
    const found = [];
    for (let row = 0; row < store.count; row++) {
      if (!last[row]) continue;
      if (album[row] < 0) found.push({ row, at: last[row] });
      else if (last[row] > latest[album[row]]) latest[album[row]] = last[row];
    }
    latest.forEach((at, one) => at && found.push({ [kind]: one, at }));
    return found.sort((a, b) => b.at - a.at).slice(0, many);
  };

  /** The albums, or the shows with an episode, that came into the vault after its first day, the newest first. */
  qaudio.arrived = (store) => {
    const { albums, added, count } = store;
    const [all, album] = store.said.centre === "show" ? [store.centred(), store.centre] : [albums.order, store.album];
    const day = new Int32Array(store.said.centre === "show" ? store.names.count : albums.count);
    let first = Infinity;
    for (let row = 0; row < count; row++) {
      first = Math.min(first, added[row]);
      if (album[row] >= 0) day[album[row]] = Math.max(day[album[row]], added[row]);
    }
    return Array.from(all).filter((one) => day[one] > first).sort((a, b) => day[b] - day[a]);
  };
})(typeof window === "undefined" ? globalThis : window);
