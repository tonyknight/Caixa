// Finding the videos a query asks for. Each part of a query is worked out once, as one byte for each
// video, and kept for a while: adding a part, or taking one away, costs almost nothing.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const KEPT = 48; // parts
  const LETTER = /[\p{L}\p{N}]/u;

  const KEYS = { names: (name) => qvideo.key(name), tags: (tag) => qvideo.tagKey(tag) };

  class Search {
    constructor(store) {
      this.store = store;
      this.kept = new Map(); // a part as text -> its bytes, the oldest first
      this.lines = store.starts.map(() => null); // each piece's titles, ready to be searched
      this.values = new Map(); // a list of values -> each as it is searched and as it is compared
    }

    /** Get ready while nothing else is going on: what is typed is then found at once. `more`: what else
     * there is to do then. */
    prepare(more = [], later = root.requestIdleCallback || ((work) => setTimeout(work, 20))) {
      const { store } = this;
      const work = [() => store.named(""), () => store.tagNamed(""), () => this.said("names"), () => this.said("tags"), () => this.said("genres"), ...this.lines.map((_, piece) => () => this.titles(piece)), ...more];
      const next = () => {
        work.shift()();
        if (work.length) later(next);
      };
      later(next);
    }

    /** The rows that match every part, in the order of all. */
    find(parts) {
      const { order, count } = this.store;
      if (!parts.length) return order;
      const all = new Uint8Array(count).fill(1);
      for (const part of parts) {
        const [bytes, wanted] = [this.part(part), part.not ? 0 : 1];
        for (let row = 0; row < count; row++) if (bytes[row] !== wanted) all[row] = 0;
      }
      const rows = new Uint32Array(count);
      let many = 0;
      for (let k = 0; k < count; k++) if (all[order[k]]) rows[many++] = order[k];
      return rows.slice(0, many);
    }

    /** One part, whatever its `not`: 1 for each video that matches. */
    part(part) {
      const key = qvideo.query.writePart({ ...part, not: false });
      let bytes = this.kept.get(key);
      if (bytes) this.kept.delete(key);
      else {
        bytes = new Uint8Array(this.store.count);
        part.values.forEach((value, k) => (part.field ? this[part.field](value, bytes) : this.word(value, part.exact[k], bytes)));
      }
      this.kept.set(key, bytes);
      if (this.kept.size > KEPT) this.kept.delete(this.kept.keys().next().value);
      return bytes;
    }

    // --- words ---

    word(value, exact, bytes) {
      const words = qvideo.words(value);
      const has = (said) => holds(said.all ?? said.words, words, exact);
      this.title(value, bytes, exact);
      this.several("credits", this.wanted("names", has), (part) => part >> 1, bytes);
      this.several("tagged", this.wanted("tags", has), (tag) => tag, bytes);
      this.one(this.wanted("genres", (said) => said.some(has)), this.store.genre, bytes);
    }

    /** What is said of the video itself: its title, a note, a caption. */
    title(value, bytes, exact = false) {
      const words = qvideo.words(value);
      if (words) for (const piece of this.lines.keys()) this.titles(piece).find(words, exact, bytes);
    }

    /** The words of a title, as they are searched. */
    text(row) {
      return this.titles(this.store.piece(row)).line(row);
    }

    titles(piece) {
      return (this.lines[piece] ??= asLines(this.store.texts[piece], this.store.starts[piece]));
    }

    // --- who, and what is shared by many ---

    artist(value, bytes) {
      this.several("credits", this.called("names", value), (part) => part >> 1, bytes);
    }

    tag(value, bytes) {
      this.several("tagged", this.called("tags", value), (tag) => tag, bytes);
    }

    /** As `tag`, without what is known to be no person. */
    with(value, bytes) {
      const { kind } = this.store.tags;
      this.several("tagged", this.called("tags", value).map((is, tag) => is && kind[tag] !== qvideo.SUBJECT), (tag) => tag, bytes);
    }

    /** More is known now, of playlists for example: what was found before counts no more. */
    forget(field) {
      for (const key of this.kept.keys()) if (key.startsWith(`${field}:`)) this.kept.delete(key);
    }

    /** People and subjects are others now. */
    forgetTags() {
      this.values.delete("tags");
      this.kept.clear();
      this.prepare();
    }

    playlist(value, bytes) {
      for (const rows of this.lists.of(value)) for (const row of rows) bytes[row] = 1;
    }

    genre(value, bytes) {
      const key = qvideo.key(value);
      const is = this.wanted("genres", (said) => said.some((one) => one.key === key));
      const has = (said) => said.some((one) => holds(one.words, qvideo.words(value), false));
      this.one(is.includes(1) ? is : this.wanted("genres", has), this.store.genre, bytes);
    }

    format(value, bytes) {
      const wanted = qvideo.fold(value.trim());
      this.one(Uint8Array.from(this.store.types.list, (type) => (type.startsWith(wanted) ? 1 : 0)), this.store.type, bytes);
    }

    browser(value, bytes) {
      const every = value === "yes";
      for (let row = 0; row < bytes.length; row++) if ((this.store.browser[row] === 2) === every) bytes[row] = 1;
    }

    // --- numbers ---

    year(value, bytes) {
      const { from, to } = qvideo.query.years(value);
      const { date, count } = this.store;
      for (let row = 0; row < count; row++) {
        const year = Math.floor(date[row] / 10000);
        if (year && year >= from && year <= to) bytes[row] = 1;
      }
    }

    date(value, bytes) {
      this.days(value, this.store.date, bytes);
    }

    added(value, bytes) {
      this.days(value, this.store.added, bytes);
    }

    played(value, bytes) {
      const { last } = this.store;
      const said = qvideo.query.days(value);
      const from = said.from ? qvideo.dawn(said.from) : 1;
      const end = said.to === Infinity ? Infinity : qvideo.dawn(said.to + 1);
      for (let row = 0; row < bytes.length; row++) if (last[row] >= from && last[row] && last[row] < end) bytes[row] = 1;
    }

    plays(value, bytes) {
      this.numbers(value, (row) => this.store.plays[row], bytes);
    }

    /** Four and a half are four. */
    stars(value, bytes) {
      this.numbers(value, (row) => Math.floor(this.store.stars[row]), bytes);
    }

    numbers(value, of, bytes) {
      const { from, to } = qvideo.query.numbers(value);
      for (let row = 0; row < bytes.length; row++) if (of(row) >= from && of(row) <= to) bytes[row] = 1;
    }

    /** What is dated only to the year or month is in a range that holds all of that year or month. */
    days(value, dates, bytes) {
      const { from, to } = qvideo.query.days(value);
      for (let row = 0; row < bytes.length; row++) {
        const day = dates[row];
        if (!day) continue;
        const [first, last] = day % 100 ? [day, day] : day % 10000 ? [day + 1, day + 31] : [day + 101, day + 1231];
        if (first >= from && last <= to) bytes[row] = 1;
      }
    }

    length(value, bytes) {
      const { from, to } = qvideo.query.lengths(value);
      const { length, count } = this.store;
      for (let row = 0; row < count; row++) if (length[row] >= from && length[row] <= to) bytes[row] = 1;
    }

    missing(what, bytes) {
      const { store } = this;
      const none = {
        date: (row) => store.date[row] % 100 === 0,
        year: (row) => store.date[row] < 10000,
        title: (row) => !store.own(row),
        artist: (row) => !store.who(row, "artist").length,
        tag: (row) => !store.tagged.of(row).length,
        genre: (row) => !store.genres.list[store.genre[row]].length,
        picture: (row) => !store.pictures[row],
      }[what];
      for (let row = 0; row < store.count; row++) if (none(row)) bytes[row] = 1;
    }

    // --- how it works ---

    /** Each name, tag or set of genres, as words and as it is compared; a name with the others it is found by. */
    said(what) {
      if (!this.values.has(what)) {
        const one = (key) => (text) => ({ key: key(text), words: qvideo.words(text) });
        if (what === "genres") this.values.set(what, this.store.genres.list.map((some) => some.map(one(qvideo.key))));
        else {
          const { name, others } = this.store[what];
          const more = (said, place) => {
            const some = (others.get(place) ?? []).map(one(KEYS[what]));
            return { ...said, keys: some.map(({ key }) => key), all: [said, ...some].map(({ words }) => words).join(" ") }; // (two spaces between them: no words are found across)
          };
          this.values.set(what, name.map(one(KEYS[what])).map(more));
        }
      }
      return this.values.get(what);
    }

    /** For each value 1 if it is wanted. */
    wanted(what, is) {
      return Uint8Array.from(this.said(what), (said) => (is(said) ? 1 : 0));
    }

    /** Those of this very name; when there is none, those whose name has these words. */
    called(what, value) {
      const [key, words] = [KEYS[what](value), qvideo.words(value)];
      const is = this.wanted(what, (said) => said.key === key || said.keys.includes(key));
      return is.includes(1) ? is : this.wanted(what, (said) => holds(said.all, words, false));
    }

    one(wanted, column, bytes) {
      if (!wanted.includes(1)) return;
      for (let row = 0; row < bytes.length; row++) if (column[row] >= 0 && wanted[column[row]]) bytes[row] = 1;
    }

    /** Videos that have one of these: `which`, `credits` or `tagged`, says what each has, and `of` whom one of that is. */
    several(which, wanted, of, bytes) {
      if (!wanted.includes(1)) return;
      const { starts, list } = this.store[which];
      for (let row = 0; row < bytes.length; row++) for (let k = starts[row]; k < starts[row + 1]; k++) if (wanted[of(list[k])]) bytes[row] = 1;
    }
  }

  /** Whether a word ends here. */
  const ends = (text, at) => at >= text.length || !LETTER.test(text[at]);

  /** Whether a text has these words: from the start of a word, and to its end if `exact`. */
  function holds(text, words, exact) {
    if (!words) return false;
    for (let at = text.indexOf(words); at >= 0; at = text.indexOf(words, at + 1)) if (!exact || ends(text, at + words.length)) return true;
    return false;
  }

  /** Text with a line for each row, from this one on. */
  function asLines(text, first) {
    const starts = [0];
    for (let at = text.indexOf("\n"); at >= 0; at = text.indexOf("\n", at + 1)) starts.push(at + 1);
    return {
      /** What stands in a row. */
      line: (row) => text.slice(starts[row - first], (starts[row - first + 1] ?? text.length + 1) - 1),
      /** Mark the lines that hold these words. */
      find(words, exact, bytes) {
        // Every word has a space before it. To look for that first would stop at every word there is.
        words = words.slice(1);
        let line = 0;
        for (let at = text.indexOf(words); at >= 0; ) {
          if (text.charCodeAt(at - 1) !== 32 || (exact && !ends(text, at + words.length))) {
            at = text.indexOf(words, at + 1);
            continue;
          }
          while (line + 1 < starts.length && starts[line + 1] <= at) line++;
          bytes[first + line] = 1;
          if (line + 1 >= starts.length) return;
          at = text.indexOf(words, starts[line + 1]);
        }
      },
    };
  }

  Object.assign(qvideo, { Search });
  Object.assign(Search, { holds });
})(typeof window === "undefined" ? globalThis : window);
