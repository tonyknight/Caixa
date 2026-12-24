// Finding the photos a query asks for. Each part of a query is worked out once, as one byte for each
// photo, and kept for a while: adding a part to a query, or taking one away, costs almost nothing.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const KEPT = 48; // parts
  const LETTER = /[\p{L}\p{N}]/u;
  // In what is searched, `\n` divides the photos, `|` what a photo says in one place from another, and
  // `\x01` a file's name from its type. None of them is ever part of a word.

  class Search {
    constructor(store) {
      this.store = store;
      this.kept = new Map(); // a part as text -> its bytes, the oldest first
      this.names = store.starts.map(() => null); // the files' names of each piece, as they are searched
      this.captions = store.texts.map(asLines);
      this.values = new Map(); // a list of values -> each as it is searched and as it is compared
      this.sameAs = new Map(); // a name as it is compared -> all the names of that person
      this.albums = new Map(); // an album's name as it is compared -> the rows in it
    }

    /** Get the files' names ready while nothing else is going on: the first word is then found at once. */
    prepare(later = root.requestIdleCallback || ((work) => setTimeout(work, 20))) {
      const next = () => {
        const piece = this.names.indexOf(null);
        if (piece < 0) return;
        this.name(piece);
        later(next);
      };
      later(next);
    }

    /** The rows of the photos that match every part, newest first. */
    find(parts) {
      const { byDate, count } = this.store;
      const found = parts.map((part) => [this.part(part), part.not ? 0 : 1]);
      if (!found.length) return byDate;
      const rows = new Uint32Array(count);
      let many = 0;
      if (found.length === 1) {
        const [[bytes, wanted]] = found;
        for (let k = 0; k < count; k++) if (bytes[byDate[k]] === wanted) rows[many++] = byDate[k];
      } else {
        next: for (let k = 0; k < count; k++) {
          for (let p = 0; p < found.length; p++) if (found[p][0][byDate[k]] !== found[p][1]) continue next;
          rows[many++] = byDate[k];
        }
      }
      return rows.slice(0, many);
    }

    /** One part, whatever its `not`: 1 for each photo that matches. */
    part(part) {
      const key = qfoto.query.writePart({ ...part, not: false });
      let bytes = this.kept.get(key);
      if (bytes) this.kept.delete(key);
      else {
        bytes = new Uint8Array(this.store.count);
        const { field } = part;
        if (field === "area") this.area(part.values.map(Number), bytes);
        else part.values.forEach((value, k) => (field ? this[field](value, bytes) : this.word(value, part.exact[k], bytes)));
      }
      this.kept.set(key, bytes);
      if (this.kept.size > KEPT) this.kept.delete(this.kept.keys().next().value);
      return bytes;
    }

    /** What people or albums are called has changed: what was found by them is not kept. */
    forget(...fields) {
      for (const key of [...this.kept.keys()]) if (fields.some((field) => key.startsWith(`${field}:`))) this.kept.delete(key);
    }

    // --- words ---

    word(value, exact, bytes) {
      const { store } = this;
      const words = qfoto.words(value);
      if (!words) return;
      this.captions.forEach((lines, piece) => lines.find(words, exact, bytes, store.starts[piece]));
      // A name ends in the file's type: `jpg` alone would find nearly every photo, and is not looked for.
      const typed = /^(.*[^\s.].*)\.(\w{2,4})$/.exec(value);
      const name = typed ? `${qfoto.words(typed[1])}\x01${qfoto.fold(typed[2])}` : words;
      // One or two digits are in the name of nearly every photo too, as an hour, a day or a minute.
      if (!/^ \d\d?$/.test(name)) store.starts.forEach((from, piece) => this.name(piece).find(name, exact, bytes, from));
      const has = (text) => {
        for (let at = text.indexOf(words); at >= 0; at = text.indexOf(words, at + 1)) if (!exact || ends(text, at + words.length)) return true;
        return false;
      };
      this.one(store.places, store.place, (said) => has(said.words), bytes);
      this.one(store.cameras, store.camera, (said) => has(said.words), bytes);
      this.one(store.events, store.event, (said) => has(said.words), bytes);
      this.many(store.people, store.who, (said) => said.names.some((name) => has(name)), bytes);
      this.many(store.paths, store.tags, (said) => has(said.words), bytes);
    }

    /** The names of a piece's files, as they are searched. */
    name(piece) {
      const { store } = this;
      if (this.names[piece]) return this.names[piece];
      const from = store.starts[piece];
      const to = store.starts[piece + 1] ?? store.count;
      const lines = [];
      for (let row = from; row < to; row++) {
        const name = store.name(row);
        const dot = name.lastIndexOf(".");
        lines.push(dot > 0 ? `${name.slice(0, dot)}\x01${name.slice(dot + 1)}` : name);
      }
      // All at once is many times quicker than name by name. (A name with a line break is not.)
      const whole = lines.join("\n ");
      const plain = lines.every((line) => !line.includes("\n"));
      const text = plain
        ? ` ${qfoto.fold(whole)}`.replace(/[^\p{L}\p{N}\n\x01]+/gu, " ").replace(/ (?=[\n\x01])/g, "")
        : lines.map((line) => line.split("\x01").map(qfoto.words).join("\x01").replace("\x01 ", "\x01")).join("\n");
      return (this.names[piece] = asLines(text));
    }

    // --- fields ---

    person(value, bytes) {
      const key = same(value);
      const names = this.sameAs.get(key) || new Set([key]);
      this.many(this.store.people, this.store.who, (said) => names.has(said.key), bytes);
    }

    event(value, bytes) {
      const key = same(value);
      this.one(this.store.events, this.store.event, (said) => said.key === key, bytes);
    }

    tag(value, bytes) {
      this.many(this.store.paths, this.store.tags, inLevels(value), bytes);
    }

    place(value, bytes) {
      this.one(this.store.places, this.store.place, inLevels(value), bytes);
    }

    /** `Nikon` finds the photos of `NIKON CORPORATION`: a maker may be called by its first words, when
     * there is none of that very name. */
    camera(value, bytes) {
      const makers = new Set(this.said(this.store.cameras).map((said) => said.levels[0]));
      const matches = inLevels(value, (name, level, depth) => depth === 0 && !makers.has(name) && level.startsWith(`${name} `));
      this.one(this.store.cameras, this.store.camera, matches, bytes);
    }

    album(value, bytes) {
      for (const row of this.albums.get(same(value)) || []) bytes[row] = 1;
    }

    /** A photo dated only to the year or month is in a range that holds all of that year or month. */
    date(value, bytes) {
      const { from, to } = qfoto.query.range(value);
      const { date, count } = this.store;
      for (let row = 0; row < count; row++) {
        const day = Math.floor(date[row] / 1e6);
        if (!day) continue;
        const [first, last] = day % 100 ? [day, day] : day % 10000 ? [day + 1, day + 31] : [day + 101, day + 1231];
        if (first >= from && last <= to) bytes[row] = 1;
      }
    }

    kind(value, bytes) {
      const wanted = value === "video" ? 1 : 0;
      const { video, count } = this.store;
      for (let row = 0; row < count; row++) if (video[row] === wanted) bytes[row] = 1;
    }

    area([south, west, north, east], bytes) {
      const { latitude, longitude, count } = this.store;
      const round = west > east; // across the middle of the Pacific, where 180 meets -180
      for (let row = 0; row < count; row++) {
        const [up, across] = [latitude[row], longitude[row]];
        if (up >= south && up <= north && (round ? across >= west || across <= east : across >= west && across <= east)) bytes[row] = 1;
      }
    }

    missing(what, bytes) {
      const { store } = this;
      const none = {
        date: (row) => store.date[row] === 0,
        place: (row) => store.place[row] < 0,
        camera: (row) => store.camera[row] < 0,
        person: (row) => store.who.start[row] === store.who.start[row + 1],
        tag: (row) => store.tags.start[row] === store.tags.start[row + 1],
        position: (row) => store.latitude[row] !== store.latitude[row],
      }[what];
      if (none) for (let row = 0; row < store.count; row++) none(row) && (bytes[row] = 1);
      else this.captions.forEach((lines, piece) => lines.blank(bytes, store.starts[piece]));
    }

    // --- values shared by many photos ---

    /** Each value of a list, as words and as it is compared. */
    said(known) {
      let said = this.values.get(known);
      if (!said || said.length !== known.list.length) this.values.set(known, (said = known.list.map(known === this.store.people ? this.named.bind(this) : described)));
      return said;
    }

    /** A person, by every name they have. */
    named(name) {
      const key = same(name);
      return { key, names: [...(this.sameAs.get(key) || [key])].map(qfoto.words) };
    }

    one(known, column, matches, bytes) {
      const wanted = Uint8Array.from(this.said(known), (said) => (matches(said) ? 1 : 0));
      if (!wanted.includes(1)) return;
      for (let row = 0; row < column.length; row++) if (column[row] >= 0 && wanted[column[row]]) bytes[row] = 1;
    }

    many(known, { start, values }, matches, bytes) {
      const wanted = Uint8Array.from(this.said(known), (said) => (matches(said) ? 1 : 0));
      if (!wanted.includes(1)) return;
      for (let row = 0; row < bytes.length; row++) {
        for (let k = start[row]; k < start[row + 1]; k++) if (wanted[values[k]]) bytes[row] = 1;
      }
    }
  }

  /** How two values are compared: without capitals, accents or spaces too many. */
  const same = (text) => qfoto.fold(String(text)).replace(/\s+/g, " ").trim();

  /** A value of the index: a name, a path of tags, or the levels of a place or a camera. */
  function described(value) {
    const levels = (Array.isArray(value) ? value : value.split("|")).filter(Boolean);
    return { key: same(value), levels: levels.map(same), words: levels.map(qfoto.words).join("|") };
  }

  /** Whether the levels written are among a value's, one beneath the other. */
  function inLevels(value, also = () => false) {
    const { names, top } = qfoto.query.levels(value);
    const wanted = names.map(same);
    return ({ levels }) => {
      const last = top ? 0 : levels.length - wanted.length;
      for (let at = 0; at <= last; at++) {
        if (wanted.every((name, k) => levels[at + k] === name || also(name, levels[at + k] || "", at + k))) return true;
      }
      return false;
    };
  }

  /** Whether a word ends here. */
  const ends = (text, at) => at >= text.length || !LETTER.test(text[at]);

  /** Text with a line for each photo. */
  function asLines(text) {
    if (Array.isArray(text)) text = text.join("\n");
    const starts = [0];
    for (let at = text.indexOf("\n"); at >= 0; at = text.indexOf("\n", at + 1)) starts.push(at + 1);
    return {
      /** Mark the lines that hold these words: from the start of a word, and to its end if `exact`. */
      find(words, exact, bytes, from) {
        let line = 0;
        for (let at = text.indexOf(words); at >= 0; ) {
          while (line + 1 < starts.length && starts[line + 1] <= at) line++;
          if (exact && !ends(text, at + words.length)) {
            at = text.indexOf(words, at + 1);
            continue;
          }
          bytes[from + line] = 1;
          if (line + 1 >= starts.length) return;
          at = text.indexOf(words, starts[line + 1]);
        }
      },
      /** Mark the lines with nothing before their first `|`. */
      blank(bytes, from) {
        starts.forEach((at, line) => {
          const next = text[at];
          if (next === undefined || next === "\n" || next === "|") bytes[from + line] = 1;
        });
      },
    };
  }

  qfoto.Search = Search;
  qfoto.same = same;
})(typeof window === "undefined" ? globalThis : window);
