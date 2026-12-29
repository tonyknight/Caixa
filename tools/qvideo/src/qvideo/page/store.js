// Everything the page knows about a vault, in columns: every artist, every person and subject, and the pieces
// of the index joined. An artist, a tag and a video are each a number from 0 here, their place.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const ROLES = ["artist", "guest"]; // (as in qvideo's `index.py`)
  const [NOT_SAID, PERSON, SUBJECT] = [0, 1, 2]; // what a tag is
  const PARTS = { people: PERSON, subjects: SUBJECT, none: 3 }; // as the answers name them
  const MARK = 16;

  /** Different values, each kept once, across pieces that number them in their own ways. */
  class Values {
    constructor() {
      this.list = [];
      this.place = new Map();
    }
    of(value) {
      const key = Array.isArray(value) ? value.join("\n") : value;
      let place = this.place.get(key);
      if (place === undefined) {
        place = this.list.length;
        this.place.set(key, place);
        this.list.push(value);
      }
      return place;
    }
  }

  /** Runs of numbers, `[first, how many, first, how many …]`, as the numbers. */
  function numbers(runs) {
    const all = [];
    for (let k = 0; k < runs.length; k += 2) for (let n = 0; n < runs[k + 1]; n++) all.push(runs[k] + n);
    return all;
  }

  /** From a database's id to a place; -1 for one that is not here. */
  function places(ids) {
    const at = new Int32Array((ids.at(-1) ?? 0) + 1).fill(-1);
    ids.forEach((id, place) => (at[id] = place));
    return (id) => at[id] ?? -1;
  }

  /** Put rows in the order of a key, a small whole number for each row. Rows with the same key stay in
   * the order they were in, so several keys are used one after another, the most important last. */
  function by(rows, key, most) {
    const starts = new Uint32Array(most + 2);
    for (let k = 0; k < rows.length; k++) starts[key[rows[k]] + 1]++;
    for (let k = 1; k < starts.length; k++) starts[k] += starts[k - 1];
    const sorted = new Uint32Array(rows.length);
    for (let k = 0; k < rows.length; k++) sorted[starts[key[rows[k]]]++] = rows[k];
    return sorted;
  }

  /** Which rows belong to each of `count` things: `owner(row, put)` says it for a row of `rows`. */
  class Groups {
    constructor(count, rows, owner) {
      this.starts = new Uint32Array(count + 2);
      for (let k = 0; k < rows.length; k++) owner(rows[k], (one) => this.starts[one + 2]++);
      for (let k = 2; k < this.starts.length; k++) this.starts[k] += this.starts[k - 1];
      this.rows = new Uint32Array(this.starts[count + 1]);
      for (let k = 0; k < rows.length; k++) owner(rows[k], (one) => (this.rows[this.starts[one + 1]++] = rows[k]));
    }
    of(one) {
      return this.rows.subarray(this.starts[one], this.starts[one + 1]);
    }
  }

  /** Numbers of which each row has several, one after another in one long list. */
  class Several {
    constructor(count) {
      this.starts = new Uint32Array(count + 1);
      this.list = new Uint32Array(count);
    }
    /** Those of `many.length` more rows from `from` on: how many each has, and all of them. */
    add(from, many, all) {
      let at = this.starts[from];
      if (at + all.length > this.list.length) {
        const more = new Uint32Array(Math.max(this.list.length * 2, at + all.length));
        more.set(this.list);
        this.list = more;
      }
      this.list.set(all, at);
      for (let k = 0; k < many.length; k++) this.starts[from + k + 1] = at += many[k];
    }
    of(row) {
      return this.list.subarray(this.starts[row], this.starts[row + 1]);
    }
    /** Put another one in the place of one, where a row has not both; without another, take it away. */
    replace(one, other) {
      let to = 0;
      for (let row = 0, k = 0; row + 1 < this.starts.length; row++) {
        const first = to;
        for (const end = this.starts[row + 1]; k < end; k++) {
          const now = this.list[k] === one ? other : this.list[k];
          if (now !== undefined && !(now === other && this.list.subarray(first, to).includes(other))) this.list[to++] = now;
        }
        this.starts[row + 1] = to;
      }
    }
  }

  class Store {
    /** `said`: the vault's manifest. `folder`: where it is, seen from the page; nothing when the page is its own. */
    constructor(said, folder = "") {
      Object.assign(this, { said, folder, base: folder && `${qvideo.address(folder)}/` });
      const { count } = said;
      const many = (Kind) => new Kind(count);
      this.count = 0; // grows as pieces arrive
      this.whole = false; // whether all have
      this.id = many(Int32Array);
      this.date = many(Int32Array); // 20040704; zeros for what is not known; 0 for no date
      this.time = many(Int32Array); // the second of the day; -1 for not known
      this.length = many(Float32Array); // seconds
      this.genre = many(Int32Array);
      this.type = many(Uint8Array);
      this.browser = many(Uint8Array); // which play it: 0 none, 1 some, 2 every one
      this.rare = new Set(); // whose sound some leave out
      this.pictures = many(Uint8Array); // its still, and those in its strip; 0 for none
      this.loud = many(Float32Array); // LUFS; 0 for not known
      this.peak = many(Float32Array); // dBFS
      this.added = many(Int32Array); // the day it came into the vault
      this.inFolder = many(Int32Array);
      this.plays = many(Uint32Array); // how often it was played
      this.last = many(Uint32Array); // when last, in minutes since 2000; 0 for never
      this.stars = many(Float32Array); // 0 for none
      this.place = many(Uint32Array); // the second to go on at
      this.left = many(Uint32Array); // when it was left there
      this.told = new Set(); // which of these there is anything of: "plays", "last" ...
      this.credits = new Several(count); // an artist's place * 2 + a role
      this.tagged = new Several(count); // the places of tags
      this.genres = new Values(); // `["Jazz", "Folk"]`
      this.types = new Values();
      this.folders = new Values();
      this.notes = new Map(); // row -> what else its name says
      this.titles = []; // each piece's titles, a line for each; split when they are asked for
      this.texts = []; // what is searched: title, note, caption
      this.files = [];
      this.marks = []; // the fingerprints, 16 letters each
      this.starts = []; // the row each piece begins at
      this.order = new Uint32Array(0); // every row: by artist, year and title, or by day and time
    }

    get byDay() {
      return this.said.centre === "day";
    }

    // --- taking in what the files hold ---

    setNames(said) {
      this.names = { ...everyone(said, said.name), sort: [], pictures: new Map() };
      this.names.sort = said.sort.split("\n").map((sort, k) => sort || this.names.name[k]);
      for (const [id, picture] of Object.entries(said.pictures)) this.names.pictures.set(this.names.at(id), picture);
    }

    setTags(said) {
      this.tags = { ...everyone(said, said.tag), kind: Uint8Array.from(said.kind, Number) };
      this.tags.sort = this.tags.name;
    }

    /** Take in one piece of the index. */
    add(piece) {
      const from = this.count;
      const { n } = piece;
      const { names, tags } = this;
      this.id.set(numbers(piece.ids), from);
      this.date.set(piece.date, from);
      this.time.set(piece.time, from);
      this.pictures.set(piece.pictures, from);
      const [genres, types, folders] = [[piece.genres, this.genres], [piece.types, this.types], [piece.folders, this.folders]].map(([values, all]) => values.map((value) => all.of(value)));
      this.credits.add(from, piece.parts, piece.who.map((part) => names.at(part >> 1) * 2 + (part & 1)));
      this.tagged.add(from, piece.tags, piece.tagged.map(tags.at));
      for (let k = 0; k < n; k++) {
        const row = from + k;
        this.length[row] = piece.length[k] / 10;
        this.genre[row] = genres[piece.genre[k]];
        this.type[row] = types[piece.type[k]];
        const plays = piece.plays.charCodeAt(k) - 48;
        this.browser[row] = plays === 3 ? 1 : plays;
        if (plays === 3) this.rare.add(row);
        this.loud[row] = piece.loud[k] / 10;
        this.peak[row] = piece.peak[k] / 10;
        this.added[row] = piece.days[piece.added[k]];
        this.inFolder[row] = folders[piece.folder[k]];
      }
      for (let k = 0; k < piece.notes.length; k += 2) this.notes.set(from + piece.notes[k], piece.notes[k + 1]);
      this.titles.push(piece.title);
      this.texts.push(piece.text);
      this.files.push(piece.file);
      this.marks.push(piece.mark);
      this.starts.push(from);
      this.count += n;
    }

    /** Take in what was done with the videos of the k-th piece. */
    addListening(k, said) {
      for (const [name, values] of Object.entries(said)) {
        this.told.add(name);
        this[name].set(name === "stars" ? values.map((stars) => stars / 10) : values, this.starts[k]);
      }
    }

    /** One was watched just now, or at that minute. `counts`: the vault has it as one play more. */
    playedAt(row, minute = qvideo.minutes(), counts = false) {
      if (counts) {
        this.plays[row] += 1;
        this.told.add("plays");
        this.sorts?.delete("plays");
      }
      if (minute <= this.last[row]) return;
      this.last[row] = minute;
      this.told.add("last");
      this.sorts?.delete("played");
    }

    /** It has so many stars now. */
    give(row, many) {
      this.stars[row] = many;
      this.told.add("stars");
      this.sorts?.delete("stars");
    }

    /** It is to go on at this second, the next time; 0: from its beginning. `minute`: when that was, minutes since 2000. */
    stay(row, second, minute) {
      this.place[row] = second;
      this.left[row] = second ? minute : 0;
      this.told.add("place").add("left");
    }

    /** All pieces are in: put them in order, and find what belongs together. */
    finish() {
      const { count, names, tags } = this;
      const every = Uint32Array.from({ length: count }, (_, row) => row);
      if (this.byDay) {
        this.order = this.byTime(every);
        this.days = this.findDays();
      } else {
        this.centre = Int32Array.from(every, (row) => this.who(row, "artist")[0] ?? -1);
        const years = this.date.map((date) => Math.floor(date / 10000) || 9999); // (those without one last)
        this.order = by(by(every, years, 9999), this.centre.map((name) => (name < 0 ? names.count : names.rank[name])), names.count + 1);
        this.orderByTitle(years);
      }
      this.groupTags();
      this.byName = new Groups(names.count, this.order, (row, put) => new Set(this.credits.of(row).map((part) => part >> 1)).forEach(put));
      this.whole = true;
      return this;
    }

    groupTags() {
      this.withTag = new Groups(this.tags.count, this.order, (row, put) => new Set(this.tagged.of(row)).forEach(put));
    }

    /** By day and time; those without a day last. The three are joined to one number, as numbers are sorted fastest. */
    byTime(rows) {
      const { date, time, count } = this;
      const keys = Float64Array.from(rows, (row) => {
        const day = date[row];
        const place = day ? (Math.floor(day / 10000) - 1000) * 372 + (Math.floor(day / 100) % 100) * 31 + (day % 100) : 3720000;
        return (place * 86402 + time[row] + 1) * count + row;
      });
      return Uint32Array.from(keys.sort(), (key) => key % count);
    }

    /** The videos of one artist and year in the order of their titles. */
    orderByTitle(years) {
      const { order, centre } = this;
      for (let from = 0, to = 1; to <= order.length; to++) {
        if (to < order.length && centre[order[to]] === centre[order[from]] && years[order[to]] === years[order[from]]) continue;
        if (to - from > 1) {
          const texts = Array.from(order.subarray(from, to), (row) => [this.text(row), row]);
          texts.sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)).forEach(([, row], k) => (order[from + k] = row));
        }
        from = to;
      }
    }

    /** Every day there is, in order: its date, and where it begins in the order of all. */
    findDays() {
      const { order, date } = this;
      const days = { date: [], start: [] };
      order.forEach((row, k) => {
        if (k && date[row] === date[order[k - 1]]) return;
        days.date.push(date[row]);
        days.start.push(k);
      });
      days.start.push(order.length);
      return days;
    }

    /** The videos between two dates, by day and time: of a day, a month, a year. */
    between(from, to) {
      const { date, start } = this.days;
      const first = date.findIndex((day) => day >= from);
      if (first < 0) return this.order.subarray(0, 0);
      const after = date.findIndex((day, k) => k >= first && (day > to || !day));
      return this.order.subarray(start[first], start[after < 0 ? date.length : after]);
    }

    // --- one video ---

    /** The piece a row is in. */
    piece(row) {
      let [low, high] = [0, this.starts.length - 1];
      while (low < high) {
        const middle = (low + high + 1) >> 1;
        if (this.starts[middle] <= row) low = middle;
        else high = middle - 1;
      }
      return low;
    }

    line(lists, row) {
      const piece = this.piece(row);
      if (typeof lists[piece] === "string") lists[piece] = lists[piece].split("\n");
      return lists[piece][row - this.starts[piece]];
    }

    /** The title it has; "" for none, as with most home videos. */
    own(row) {
      return this.line(this.titles, row);
    }

    /** What it is called: its title, who is in it, or when it was. */
    title(row) {
      const [own, tags] = [this.own(row), this.tagsOf(row)];
      if (own || tags.length) return own || tags.map((tag) => this.tags.name[tag]).join(", ");
      return this.byDay && this.date[row] ? [qvideo.day(this.date[row]), qvideo.clock(this.time[row])].filter(Boolean).join(", ") : this.stem(row);
    }

    /** What it is searched by, and sorted by when titles are sorted. (`texts` stay whole: they are searched so.) */
    text(row) {
      return this.line((this.parted ??= [...this.texts]), row);
    }

    file(row) {
      return this.line(this.files, row).replace("\t", () => this.own(row));
    }

    /** The name of its file without the ending. */
    stem(row) {
      return this.file(row).replace(/\.[^.]*$/, "");
    }

    path(row) {
      const folder = this.folders.list[this.inFolder[row]];
      return folder ? `${folder}/${this.file(row)}` : this.file(row);
    }

    /** Where the browser finds it. */
    film(row) {
      return this.base + qvideo.address(this.path(row));
    }

    /** By how much to turn it down, so that everything is as loud as the vault's setting; 1 as long as it was not measured. */
    gain(row) {
      const loud = this.said.play.even_volume && this.loud[row];
      return loud ? Math.min(1, 10 ** (Math.min(this.said.loudness - loud, -1 - this.peak[row]) / 20)) : 1;
    }

    /** Its still: `s` for small, `l` for large, `strip` for ten beside each other; "" without one. */
    still(row, size = "s") {
      return this.pictures[row] > (size === "strip" ? 1 : 0) ? this.picture(this.mark(row), size) : "";
    }

    /** The address of a picture by its name; "" without one. */
    picture(name, size = "s") {
      return name && `${this.base}.qvideo/stills/${name}-${size}.jpg`;
    }

    /** The artists, or the guests. */
    who(row, role) {
      const wanted = ROLES.indexOf(role);
      return Array.from(this.credits.of(row)).filter((part) => (part & 1) === wanted).map((part) => part >> 1);
    }

    /** Its tags, as they are named; or only the people, the subjects. */
    tagsOf(row, kind) {
      const all = Array.from(this.tagged.of(row));
      return kind === undefined ? all : all.filter((tag) => this.tags.kind[tag] === kind);
    }

    /** A video's lasting name: the first 16 letters of its fingerprint. */
    mark(row) {
      const piece = this.piece(row);
      const at = (row - this.starts[piece]) * MARK;
      return this.marks[piece].slice(at, at + MARK);
    }

    /** The videos of many lasting names at once; undefined for those that are not here. */
    findAll(wanted) {
      const rows = new Map(wanted.map((mark) => [mark, undefined]));
      this.marks.forEach((marks, piece) => {
        for (let k = 0; k * MARK < marks.length; k++) {
          const mark = marks.slice(k * MARK, (k + 1) * MARK);
          if (rows.has(mark)) rows.set(mark, this.starts[piece] + k);
        }
      });
      return wanted.map((mark) => rows.get(mark));
    }

    /** The video of a lasting name, of 16 letters or more; -1 when it is not here. */
    find(mark) {
      const wanted = String(mark).slice(0, MARK).toLowerCase();
      if (!/^[0-9a-f]{16}$/.test(wanted)) return -1;
      for (const [piece, marks] of this.marks.entries()) {
        for (let at = marks.indexOf(wanted); at >= 0; at = marks.indexOf(wanted, at + 1)) if (at % MARK === 0) return this.starts[piece] + at / MARK;
      }
      return -1;
    }

    // --- everyone ---

    /** An artist by name, however it is written; -1 when nobody here has it. */
    named(name) {
      return lookedUp(this.names, name, qvideo.key);
    }

    /** A person or a subject by name. */
    tagNamed(name) {
      return lookedUp(this.tags, name, qvideo.tagKey);
    }

    /** Every artist with a video of their own, in the order of the alphabet. */
    artists() {
      const { count, rank, videos } = this.names;
      return by(Uint32Array.from({ length: count }, (_, place) => place).filter((place) => videos[place]), rank, count);
    }

    /** The tags nobody has said yet what they are, those of the most videos first. */
    unanswered() {
      return this.byDay ? this.tagsThatAre(NOT_SAID).sort((one, other) => this.tags.videos[other] - this.tags.videos[one]) : new Uint32Array(0);
    }

    /** It is said now who or what a tag is: one of the `people`, one of the `subjects`, or `none`. `same`: the other one that it is, which is
     * `part` if nobody has said yet what that one is. */
    answered(tag, part, same) {
      const { tags } = this;
      if (same === undefined || tags.kind[same] === NOT_SAID) tags.kind[same ?? tag] = PARTS[part];
      if (same === undefined && part !== "none") return;
      const names = [tags.name[tag], ...(tags.others.get(tag) ?? [])];
      this.tagNamed(""); // (from here on it is known who is called how)
      for (const [key, place] of tags.keys) if (place === tag) same === undefined ? tags.keys.delete(key) : tags.keys.set(key, same);
      for (const name of names) same === undefined ? tags.exact.delete(name) : tags.exact.set(name, same);
      tags.kind[tag] = PARTS.none;
      tags.others.delete(tag);
      this.tagged.replace(tag, same);
      this.groupTags();
      if (same === undefined) return;
      tags.others.set(same, [...new Set([...(tags.others.get(same) ?? []), ...names])].filter((name) => name !== tags.name[same]));
      tags.videos[same] = this.withTag.of(same).length;
      if (!tags.stands.has(same) && tags.stands.has(tag)) tags.stands.set(same, tags.stands.get(tag));
    }

    /** Every person, or every subject, in the order of the alphabet. */
    tagsThatAre(kind) {
      const { count, rank, kind: kinds } = this.tags;
      return by(Uint32Array.from({ length: count }, (_, place) => place).filter((place) => kinds[place] === kind), rank, count);
    }

    /** An artist has another picture now. */
    setPicture(name, { picture }) {
      this.names.pictures.set(name, picture);
    }

    /** Other texts are there now: `[[piece, its mark] …]`. What did not change is not read again. */
    setAbout(about) {
      const before = new Map(this.said.about);
      if (this.read) this.read = new Map(about.map(([piece, mark]) => [piece, before.get(piece) === mark ? this.read.get(piece) : mark]));
      this.said.about = about;
    }

    /** What `about.md` says of an artist, or a promise of it; nothing without one. */
    known(name) {
      const id = this.names.ids[name];
      const piece = Math.floor(id / this.said.together);
      this.read ??= new Map(this.said.about);
      const mark = this.read.get(piece);
      if (typeof mark !== "string") return mark instanceof Promise ? mark.then((all) => all[id]) : mark?.[id];
      const coming = qvideo.load(`${this.base}.qvideo/page/data/about/${piece}.js?${mark}`);
      this.read.set(piece, coming);
      return coming.then((all) => (this.read.set(piece, all), all[id]));
    }

    /** An artist's picture; without one, a still of theirs, or their letters. */
    portrait(name, more = "") {
      const own = this.names.pictures.get(name);
      const picture = this.picture(own ?? this.names.stands.get(name), more ? "l" : "s");
      return qvideo.picture(picture, this.names.name[name], `${more}${own ? ".portrait" : ""}`);
    }
  }

  /** Everyone in a file of names: `names.js` or `tags.js`. */
  function everyone(said, lines) {
    const ids = numbers(said.ids);
    const at = places(ids);
    return {
      count: ids.length, ids, at, name: ids.length ? lines.split("\n") : [], videos: said.videos, rank: said.rank,
      links: new Map(Object.entries(said.links).map(([id, links]) => [at(id), links])),
      stands: new Map(Object.entries(said.stands).map(([id, still]) => [at(id), still])), // the still of a video of theirs
      others: new Map(Object.entries(said.others).map(([id, names]) => [at(id), names])), // their other names
    };
  }

  function lookedUp(all, name, key) {
    all.exact ??= new Map(all.name.map((one, place) => [one, place]));
    all.keys ??= new Map([...Array.from(all.others, ([place, names]) => names.map((one) => [key(one), place])).flat(), ...all.name.map((one, place) => [key(one), place])]);
    return all.exact.get(name) ?? all.keys.get(key(name)) ?? -1;
  }

  /** The place of each value among the different ones there are, smallest first. */
  function ranks(values) {
    const sorted = [...new Set(values)].sort((a, b) => a - b);
    const rank = new Map(sorted.map((value, k) => [value, k]));
    return Uint32Array.from(values, (value) => rank.get(value));
  }

  Object.assign(qvideo, { Store, Groups, ROLES, NOT_SAID, PERSON, SUBJECT });
  Object.assign(Store, { by, ranks });
})(typeof window === "undefined" ? globalThis : window);
