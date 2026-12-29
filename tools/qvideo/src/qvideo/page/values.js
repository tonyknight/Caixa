// What some videos have in common: who made them, who is in them, genres, years and kinds, and how many
// have each. The tiles, the dashboard and the suggestions are made from it.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});

  /** Count things that are numbered: `each(row, put)` says which a video has. Each is counted once for it, or as often as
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
  const listed = (many, { name, rank }) =>
    Array.from(qvideo.Store.by(Uint32Array.from(many.keys()).filter((one) => many[one]), rank, rank.length), (place) => ({ place, value: name[place], count: many[place] }));

  /** How many videos each year has: `days` has a day for each, as 19420617, or 0. */
  function byYear(rows, days) {
    const many = new Uint32Array(10000);
    for (const row of rows) many[Math.floor(days[row] / 10000)]++;
    return Array.from(many, (count, year) => ({ value: String(year), count })).filter((one, year) => year && one.count);
  }

  /** The artists of a video, with its guests or without. */
  const artists = ({ credits: { starts, list } }, guests) => (row, put) => {
    for (let k = starts[row]; k < starts[row + 1]; k++) if (guests || !(list[k] & 1)) put(list[k] >> 1);
  };
  /** The tags of a video, of one kind or of all. */
  const tags = (store, wanted) => {
    const { tagged: { starts, list }, tags: { kind } } = store;
    return (row, put) => {
      for (let k = starts[row]; k < starts[row + 1]; k++) if (wanted === undefined || kind[list[k]] === wanted) put(list[k]);
    };
  };
  const ofKind = (store, rows, wanted) => listed(counted(store.tags.count, rows, tags(store, wanted)), store.tags);

  const kinds = {
    artist: (store, rows) => listed(counted(store.names.count, rows, artists(store, true)), store.names),
    tag: (store, rows) => ofKind(store, rows),
    person: (store, rows) => ofKind(store, rows, qvideo.PERSON),
    subject: (store, rows) => ofKind(store, rows, qvideo.SUBJECT),
    /** Whom `with:` finds: every tag but those that are known to be no person. */
    with: (store, rows) => kinds.tag(store, rows).filter(({ place }) => store.tags.kind[place] !== qvideo.SUBJECT),

    genre(store, rows) {
      const many = new Uint32Array(store.genres.list.length);
      for (const row of rows) many[store.genre[row]]++;
      const found = new Map();
      many.forEach((count, set) => count && store.genres.list[set].forEach((genre) => found.set(genre, (found.get(genre) ?? 0) + count)));
      return [...found].map(([value, count]) => ({ value, count, words: qvideo.words(value) })).sort((a, b) => (a.words < b.words ? -1 : 1));
    },

    format(store, rows) {
      const many = new Uint32Array(store.types.list.length);
      for (const row of rows) many[store.type[row]]++;
      return store.types.list.map((value, place) => ({ value, count: many[place] })).filter((one) => one.count).sort((a, b) => b.count - a.count);
    },

    browser(store, rows) {
      const some = rows.reduce((all, row) => all + (store.browser[row] === 2 ? 0 : 1), 0);
      return some ? [{ value: "yes", count: rows.length - some }, { value: "no", count: some }].filter(({ count }) => count) : [];
    },

    year: (store, rows) => byYear(rows, store.date),
    added: (store, rows) => byYear(rows, store.added),
    played(store, rows) {
      const begins = Array.from({ length: 200 }, (_, k) => qvideo.dawn((2000 + k) * 10000 + 101));
      const year = (minute) => {
        let k = Math.floor(minute / 525960); // (a year has so many minutes; it is that one, or the next)
        if (begins[k + 1] <= minute) k++;
        else if (begins[k] > minute) k--;
        return (2000 + k) * 10000;
      };
      return byYear(rows, Int32Array.from(store.last, (at) => at && year(at)));
    },
  };

  /** What there is of a field among these videos, with how many have each. */
  qvideo.among = (store, rows, field) => kinds[field](store, rows);

  /** Decades from years: `{ value: "1970s", years: [the first, the last], count }`. */
  qvideo.decades = (years) => {
    const found = new Map();
    for (const { value, count } of years) {
      const first = Math.floor(Number(value) / 10) * 10;
      const one = found.get(first) ?? found.set(first, { value: `${first}s`, years: [first, first + 9], count: 0 }).get(first);
      one.count += count;
    }
    return [...found.values()];
  };

  /** What needs an answer: the tags nobody has said yet what they are, and the videos without a date; and how many it is together. */
  qvideo.questions = (store) => {
    if (!store.byDay) return { tags: [], undated: [], many: 0 }; // (entertainment has neither tags nor days)
    const { date, start } = store.days;
    const [tags, undated] = [store.unanswered(), store.order.subarray(date.at(-1) ? store.order.length : start.at(-2))];
    return { tags, undated, many: tags.length + undated.length };
  };

  /** How many there are of what a view shows, by the view's name, as it stands on the left. */
  qvideo.howMany = (store) => {
    const { said, order } = store;
    const many = (field) => qvideo.among(store, order, field).length;
    const each = {
      artists: () => store.artists().length, videos: () => store.count, genres: () => many("genre"), decades: () => qvideo.decades(qvideo.among(store, order, "year")).length,
      years: () => many("year"), people: () => store.tagsThatAre(qvideo.PERSON).length, subjects: () => store.tagsThatAre(qvideo.SUBJECT).length,
      ...(store.lists && { playlists: () => store.lists.all.length }),
    };
    return { ...Object.fromEntries(said.views.filter((view) => each[view]).map((view) => [view, each[view]()])), ...(store.byDay && { questions: qvideo.questions(store).many }) };
  };

  /** The years for a chart: a bar for each, or for ten or a hundred of them where they are far apart; and ten bars, which have a
   * name, after ten. Nothing for fewer than three years. `{ step, most, groups: [{ name, years, count, bars }] }`, a bar as a group. */
  qvideo.spread = (years) => {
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

  /** Those with the most: of artists (not of guests), people, subjects or genres. `by`: how often their videos were played, where
   * enough of them were to say it, else how many videos they have. `all`: how many there are. */
  qvideo.top = (store, field, most = 10) => {
    const { names, genres, genre, plays, order, told } = store;
    let [texts, rank, each] = field === "artist" ? [names.name, names.rank, artists(store, false)] : [store.tags.name, store.tags.rank, tags(store, { person: qvideo.PERSON, subject: qvideo.SUBJECT }[field])];
    if (field === "genre") {
      texts = [...new Set(genres.list.flat())];
      rank = texts.map((text) => qvideo.words(text));
      const place = new Map(texts.map((text, k) => [text, k]));
      const sets = genres.list.map((some) => some.map((one) => place.get(one)));
      each = (row, put) => sets[genre[row]].forEach(put);
    }
    const count = counted(texts.length, order, each);
    const there = Array.from(count.keys()).filter((one) => count[one]);
    const often = told.has("plays") && counted(texts.length, order, each, plays);
    const by = often && there.filter((one) => often[one]).length >= Math.min(most, there.length) ? "plays" : "count";
    const many = by === "plays" ? often : count;
    there.sort((a, b) => many[b] - many[a] || count[b] - count[a] || (rank[a] < rank[b] ? -1 : 1));
    return { by, all: there.length, top: there.slice(0, most).map((place) => ({ place, value: texts[place], many: many[place] })) };
  };

  /** Up to four stills for each of several things: `each(row, put)` as above. For a picture made of them. */
  qvideo.stillsOf = (store, count, rows, each) => {
    const stills = Array.from({ length: count }, () => []);
    let left = count; // those that have fewer than four yet
    let still;
    const put = (one) => stills[one].length < 4 && stills[one].push(still) === 4 && left--;
    for (const row of rows) {
      if (!left) break;
      if (!store.pictures[row]) continue;
      still = store.mark(row);
      each(row, put);
    }
    return stills;
  };

  /** The videos with the most of something, at most so many: `plays`, `last` … */
  function most(store, column, many) {
    const of = store[column];
    let rows = store.order.filter((row) => of[row]);
    if (rows.length > many) {
      const least = Float64Array.from(rows, (row) => of[row]).sort()[rows.length - many]; // (quicker than to sort all of the videos)
      rows = rows.filter((row) => of[row] >= least);
    }
    return Uint32Array.from(Array.from(rows).sort((a, b) => of[b] - of[a]).slice(0, many));
  }
  qvideo.most = (store, many) => most(store, "plays", many);
  /** What was watched lately, the latest first. */
  qvideo.lately = (store, many = 40) => most(store, "last", many);
  /** What was begun, and not watched to its end, the latest first. */
  qvideo.begun = (store, many = 40) => most(store, "left", store.count).filter((row) => store.place[row]).slice(0, many);
  /** The days of the same date as `today`, 20261229, in years before it, the latest first: each with its videos. */
  qvideo.onThisDay = (store, today) => {
    const { date, start } = store.days;
    const same = (day) => day % 100 > 0 && day % 10000 === today % 10000 && day < today;
    return date.flatMap((day, k) => (same(day) ? [{ day, rows: store.order.subarray(start[k], start[k + 1]) }] : [])).reverse();
  };
  /** What came into the vault after its first day, the newest first. */
  qvideo.arrived = (store, many = 40) => {
    const first = store.added.reduce((one, day) => Math.min(one, day), Infinity);
    return most(store, "added", store.count).filter((row) => store.added[row] > first).slice(0, many);
  };
})(typeof window === "undefined" ? globalThis : window);
