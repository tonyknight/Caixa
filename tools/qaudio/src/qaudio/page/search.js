// Finding the recordings a query asks for. Each part of a query is worked out once, as one byte for each
// recording, and kept for a while: adding a part, or taking one away, costs almost nothing.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const KEPT = 48; // parts
  const LETTER = /[\p{L}\p{N}]/u;
  const [ARTIST, GUEST, COMPOSER, SHOW, STATION] = [0, 1, 2, 3, 4]; // (as in `qaudio.ROLES`)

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
      const work = [() => store.of(0), () => store.named(""), () => store.byTitle, () => this.said("names"), () => this.said("albums"), () => this.said("genres"), () => this.rowOf, ...this.lines.map((_, piece) => () => this.titles(piece)), ...more];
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

    /** One part, whatever its `not`: 1 for each recording that matches. */
    part(part) {
      const key = qaudio.query.writePart({ ...part, not: false });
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
      const words = qaudio.words(value);
      const has = (said) => holds(said.words, words, exact);
      this.title(value, bytes, exact);
      this.named(this.wanted("names", has), [ARTIST, GUEST, COMPOSER, SHOW], bytes);
      this.one(this.wanted("albums", has), this.store.album, bytes);
      this.one(this.wanted("genres", (said) => said.some(has)), this.store.genre, bytes);
    }

    title(value, bytes, exact = false) {
      const words = qaudio.words(value);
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
      this.named(this.called("names", value), [ARTIST, GUEST], bytes);
    }

    composer(value, bytes) {
      this.named(this.called("names", value), [COMPOSER], bytes);
    }

    show(value, bytes) {
      this.named(this.called("names", value), [SHOW], bytes);
    }

    station(value, bytes) {
      this.named(this.called("names", value), [STATION], bytes);
    }

    with(value, bytes) {
      const wanted = this.called("names", value);
      this.named(wanted, null, bytes);
      this.store.everyCredit((row, name) => wanted[name] && (bytes[row] = 1));
    }

    /** More is known now, of who had a part, or of playlists: what was found before counts no more. */
    forget(field) {
      for (const key of this.kept.keys()) if (key.startsWith(`${field}:`)) this.kept.delete(key);
    }

    /** The words of the songs, once they were read. */
    lyrics(value, bytes) {
      const words = qaudio.words(value);
      for (const [row, text] of this.store.lyrics ?? []) if (holds(text, words, false)) bytes[row] = 1;
    }

    playlist(value, bytes) {
      for (const rows of this.lists.of(value)) for (const row of rows) bytes[row] = 1;
    }

    album(value, bytes) {
      this.one(this.called("albums", value), this.store.album, bytes);
    }

    genre(value, bytes) {
      const key = qaudio.key(value);
      const is = this.wanted("genres", (said) => said.some((one) => one.key === key));
      const has = (said) => said.some((one) => holds(one.words, qaudio.words(value), false));
      this.one(is.includes(1) ? is : this.wanted("genres", has), this.store.genre, bytes);
    }

    format(value, bytes) {
      const wanted = qaudio.fold(value.trim());
      this.one(Uint8Array.from(this.store.kinds.list, (kind) => (kind.startsWith(wanted) ? 1 : 0)), this.store.kind, bytes);
    }

    // --- numbers ---

    year(value, bytes) {
      const { from, to } = qaudio.query.years(value);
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
      const { last, before } = this.store;
      const said = qaudio.query.days(value);
      const from = said.from ? qaudio.dawn(said.from) : 1;
      const end = said.to === Infinity ? Infinity : qaudio.dawn(said.to + 1);
      for (let row = 0; row < bytes.length; row++) if (last[row] >= from && last[row] && last[row] < end) bytes[row] = 1;
      for (let k = 0; k < before.length; k += 2) if (before[k + 1] >= from && before[k + 1] < end) bytes[before[k]] = 1;
    }

    plays(value, bytes) {
      this.numbers(value, (row) => this.store.plays[row], bytes);
    }

    /** Four and a half are four. */
    stars(value, bytes) {
      this.numbers(value, (row) => Math.floor(this.store.stars[row]), bytes);
    }

    numbers(value, of, bytes) {
      const { from, to } = qaudio.query.numbers(value);
      for (let row = 0; row < bytes.length; row++) if (of(row) >= from && of(row) <= to) bytes[row] = 1;
    }

    heard(value, bytes) {
      const wanted = value === "yes";
      for (let row = 0; row < bytes.length; row++) if (this.store.heard[row] > 0 === wanted) bytes[row] = 1;
    }

    /** What is dated only to the year or month is in a range that holds all of that year or month. */
    days(value, dates, bytes) {
      const { from, to } = qaudio.query.days(value);
      for (let row = 0; row < bytes.length; row++) {
        const day = dates[row];
        if (!day) continue;
        const [first, last] = day % 100 ? [day, day] : day % 10000 ? [day + 1, day + 31] : [day + 101, day + 1231];
        if (first >= from && last <= to) bytes[row] = 1;
      }
    }

    length(value, bytes) {
      const { from, to } = qaudio.query.lengths(value);
      const { length, count } = this.store;
      for (let row = 0; row < count; row++) if (length[row] >= from && length[row] <= to) bytes[row] = 1;
    }

    missing(what, bytes) {
      const { store } = this;
      const none = {
        cover: (row) => !store.cover(row),
        year: (row) => store.date[row] < 10000,
        date: (row) => store.date[row] % 100 === 0,
        genre: (row) => !store.genres.list[store.genre[row]].length,
        album: (row) => store.album[row] < 0,
        artist: (row) => !store.who(row, store.said.centre).length,
      }[what];
      for (let row = 0; row < store.count; row++) if (none(row)) bytes[row] = 1;
    }

    // --- how it works ---

    /** Each name, album or set of genres, as words and as it is compared. */
    said(what) {
      if (!this.values.has(what)) {
        const { names, albums, genres } = this.store;
        const one = (text) => ({ key: qaudio.key(text), words: qaudio.words(text) });
        this.values.set(what, what === "genres" ? genres.list.map((some) => some.map(one)) : (what === "names" ? names.name : albums.title).map(one));
      }
      return this.values.get(what);
    }

    /** For each value 1 if it is wanted. */
    wanted(what, is) {
      return Uint8Array.from(this.said(what), (said) => (is(said) ? 1 : 0));
    }

    /** Those of this very name; when there is none, those whose name has these words. */
    called(what, value) {
      const [key, words] = [qaudio.key(value), qaudio.words(value)];
      const is = this.wanted(what, (said) => said.key === key);
      return is.includes(1) ? is : this.wanted(what, (said) => holds(said.words, words, false));
    }

    one(wanted, column, bytes) {
      if (!wanted.includes(1)) return;
      for (let row = 0; row < bytes.length; row++) if (column[row] >= 0 && wanted[column[row]]) bytes[row] = 1;
    }

    /** The row of each credit. */
    get rowOf() {
      if (!this.rows) {
        const { partsOf, count } = this.store;
        this.rows = new Uint32Array(partsOf[count]);
        for (let row = 0; row < count; row++) this.rows.fill(row, partsOf[row], partsOf[row + 1]);
      }
      return this.rows;
    }

    /** Recordings on which one of these names has one of these roles; null for any. */
    named(wanted, roles, bytes) {
      if (!wanted.includes(1)) return;
      const { parts } = this.store;
      const { rowOf } = this;
      const mask = roles ? roles.reduce((all, role) => all | (1 << role), 0) : 255;
      for (let k = 0; k < rowOf.length; k++) if (wanted[parts[k] >> 3] && mask & (1 << (parts[k] & 7))) bytes[rowOf[k]] = 1;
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

  Object.assign(qaudio, { Search });
  Object.assign(Search, { holds });
})(typeof window === "undefined" ? globalThis : window);
