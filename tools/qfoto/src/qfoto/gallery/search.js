// Finding the photos a query asks for. Each part of a query is worked out once, as one byte for each
// photo, and kept for a while: adding a part to a query, or taking one away, costs almost nothing.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const KEPT = 48; // parts
  const LETTER = /[\p{L}\p{N}]/u;
  const DATED = /^\/\d+\]\.\w+$/; // in the index: the date left out, a number, and the file's type
  // In what is searched, `\n` divides the photos, `|` what a photo says in one place from another, and
  // `\x01` a file's name from its type. None of them is ever part of a word.

  class Search {
    constructor(store) {
      this.store = store;
      this.kept = new Map(); // a part as text -> its bytes, the oldest first
      this.dated = store.starts.map(() => null); // each piece's files named by their date, as searched
      this.named = store.starts.map(() => null); // and the others
      this.texts = store.starts.map(() => null); // each piece's captions, headlines and sources
      this.values = new Map(); // a list of values -> each as it is searched and as it is compared
      this.sameAs = store.persons?.sameAs ?? new Map(); // a name as it is compared -> all the names of that person
      this.albums = []; // `{ levels, rows }`: an album's folders and name, and the photos in it
    }

    /** Get the files' names ready while nothing else is going on: what is typed is then found at once. */
    prepare(later = root.requestIdleCallback || ((work) => setTimeout(work, 20))) {
      const pieces = [...this.store.starts.keys()];
      const work = [
        ...pieces.flatMap((piece) => [() => this.captions(piece), () => this.others(piece)]),
        ...[this.store.who, this.store.tags].map((many) => () => many.rows),
        ...pieces.map((piece) => () => this.dates(piece)),
      ];
      const next = () => {
        work.shift()?.();
        if (work.length) later(next);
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

    /** How many photos match, in steps, so that whoever counts can stop to let something else go
     * first: `yield`s, and returns the number. What it finds is not kept. */
    *counting(parts) {
      const { count } = this.store;
      const all = new Uint8Array(count).fill(1);
      for (const part of parts) {
        const bytes = this.kept.get(nameOf(part)) || new Uint8Array(count);
        if (!this.kept.has(nameOf(part))) for (const _ of this.steps(part, bytes)) yield;
        yield;
        const wanted = part.not ? 0 : 1;
        for (let row = 0; row < count; row++) if (bytes[row] !== wanted) all[row] = 0;
        yield;
      }
      let many = 0;
      for (let row = 0; row < count; row++) many += all[row];
      return many;
    }

    /** One part, whatever its `not`: 1 for each photo that matches. */
    part(part) {
      const key = nameOf(part);
      let bytes = this.kept.get(key);
      if (bytes) this.kept.delete(key);
      else {
        bytes = new Uint8Array(this.store.count);
        for (const _ of this.steps(part, bytes));
      }
      this.kept.set(key, bytes);
      if (this.kept.size > KEPT) this.kept.delete(this.kept.keys().next().value);
      return bytes;
    }

    *steps({ field, values, exact }, bytes) {
      if (field === "area") this.area(values.map(Number), bytes);
      else {
        for (let k = 0; k < values.length; k++) {
          if (field) yield this[field](values[k], bytes);
          else yield* this.word(values[k], exact[k], bytes);
        }
      }
    }

    /** What albums there are has changed, for one: what was found by these fields is not kept. */
    forget(...fields) {
      for (const key of [...this.kept.keys()]) if (fields.some((field) => key.startsWith(`${field}:`))) this.kept.delete(key);
    }

    // --- words ---

    *word(value, exact, bytes) {
      const { store } = this;
      const words = qfoto.words(value);
      if (!words) return;
      const each = function* (find) {
        for (const piece of store.starts.keys()) yield find(piece);
      };
      yield* each((piece) => this.captions(piece).find(words, exact, bytes));
      // A name ends in the file's type: `jpg` alone would find nearly every photo, and is not looked for.
      const typed = /^(.*[^\s.].*)\.(\w{2,4})$/.exec(value);
      const stem = typed ? qfoto.words(typed[1]) : words;
      const name = typed ? `${stem}\x01${qfoto.fold(typed[2])}` : words;
      // One or two digits are in the name of nearly every photo too, as an hour, a day or a minute.
      if (!/^ \d\d?$/.test(name)) yield* each((piece) => this.others(piece).find(name, exact, bytes));
      if (/^[ \d]{4,}$/.test(stem)) yield* each((piece) => this.dates(piece).find(name, exact, bytes));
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

    captions(piece) {
      return (this.texts[piece] ??= asLines(this.store.texts[piece], this.within(piece)));
    }

    /** The files of a piece that qfoto named by their date and a number: only digits can find them. */
    dates(piece) {
      if (this.dated[piece]) return this.dated[piece];
      const { names, date } = this.store;
      const lines = [];
      const rows = [];
      for (const row of this.within(piece)) {
        const name = names[row];
        if (!DATED.test(name)) continue;
        const d = String(date[row]);
        const end = name.indexOf("]");
        rows.push(row);
        lines.push(` ${d.slice(0, 4)} ${d.slice(4, 6)} ${d.slice(6, 8)} ${d.slice(8, 10)} ${d.slice(10, 12)} ${d.slice(12)} ${name.slice(1, end)}\x01${name.slice(end + 2).toLowerCase()}`);
      }
      return (this.dated[piece] = asLines(lines.join("\n"), rows));
    }

    /** The other files of a piece: names that were given, or that say more than the date. */
    others(piece) {
      if (this.named[piece]) return this.named[piece];
      const lines = [];
      const rows = [];
      for (const row of this.within(piece)) {
        if (DATED.test(this.store.names[row])) continue;
        const name = this.store.name(row);
        const dot = name.lastIndexOf(".");
        rows.push(row);
        lines.push(dot > 0 ? `${qfoto.words(name.slice(0, dot))}\x01${qfoto.fold(name.slice(dot + 1))}` : qfoto.words(name));
      }
      return (this.named[piece] = asLines(lines.join("\n"), rows));
    }

    /** The rows of a piece. */
    within(piece) {
      const { starts, count } = this.store;
      const from = starts[piece];
      return Uint32Array.from({ length: (starts[piece + 1] ?? count) - from }, (_, k) => from + k);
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
      const matches = inLevels(value);
      for (const { levels, rows } of this.albums) if (matches({ levels: levels.map(same) })) for (const row of rows) bytes[row] = 1;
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
      else store.starts.forEach((_, piece) => this.captions(piece).blank(bytes));
    }

    // --- values shared by many photos ---

    /** Each value of a list, as words and as it is compared. */
    said(known) {
      let said = this.values.get(known);
      if (!said || said.length !== known.list.length) {
        said = known.list.map(known === this.store.people ? (name) => this.known(name) : described);
        this.values.set(known, said);
      }
      return said;
    }

    /** A person, by every name they have. */
    known(name) {
      const key = same(name);
      return { key, names: [...(this.sameAs.get(key) || [key])].map(qfoto.words) };
    }

    one(known, column, matches, bytes) {
      const said = this.said(known);
      const wanted = new Uint8Array(said.length + 1); // the first is for none, which is -1
      for (let k = 0; k < said.length; k++) if (matches(said[k])) wanted[k + 1] = 1;
      if (!wanted.includes(1)) return;
      for (let row = 0; row < column.length; row++) bytes[row] |= wanted[column[row] + 1];
    }

    many(known, { rows, values }, matches, bytes) {
      const wanted = Uint8Array.from(this.said(known), (said) => (matches(said) ? 1 : 0));
      if (!wanted.includes(1)) return;
      for (let k = 0; k < rows.length; k++) if (wanted[values[k]]) bytes[rows[k]] = 1;
    }
  }

  /** A part as text, whatever its `not`. */
  const nameOf = (part) => qfoto.query.writePart({ ...part, not: false });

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

  /** Text with a line for each of these rows. */
  function asLines(text, rows) {
    const starts = [0];
    for (let at = text.indexOf("\n"); at >= 0; at = text.indexOf("\n", at + 1)) starts.push(at + 1);
    return {
      /** Mark the lines that hold these words: from the start of a word, and to its end if `exact`. */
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
          bytes[rows[line]] = 1;
          if (line + 1 >= starts.length) return;
          at = text.indexOf(words, starts[line + 1]);
        }
      },
      /** Mark the lines with nothing before their first `|`. */
      blank(bytes) {
        starts.forEach((at, line) => {
          const next = text[at];
          if (next === undefined || next === "\n" || next === "|") bytes[rows[line]] = 1;
        });
      },
    };
  }

  qfoto.Search = Search;
  qfoto.same = same;
})(typeof window === "undefined" ? globalThis : window);
