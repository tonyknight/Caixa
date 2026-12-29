// Everything the gallery knows about every photo, in columns: the pieces of the index joined.
//
// A photo is a row, a number from 0. `byDate` lists the rows newest first, undated ones last; every
// list of photos in the gallery is a part of it, so it is sorted once.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});

  /** Different values, each kept once, across pieces that number them in their own ways. */
  class Values {
    constructor(key = (value) => value) {
      this.list = [];
      this.key = key;
      this.place = new Map();
    }
    of(value) {
      const key = this.key(value);
      let place = this.place.get(key);
      if (place === undefined) {
        place = this.list.length;
        this.place.set(key, place);
        this.list.push(value);
      }
      return place;
    }
  }

  class Store {
    constructor(count) {
      this.count = 0; // grows as pieces arrive
      const many = (Kind) => new Kind(count);
      this.id = many(Int32Array);
      this.date = many(Float64Array); // 20230704183005; zeros for what is not known; 0 for no date
      this.shape = many(Float32Array); // width / height
      this.folder = many(Int32Array);
      this.place = many(Int32Array); // -1 for none, like camera and event
      this.camera = many(Int32Array);
      this.event = many(Int32Array);
      this.video = many(Uint8Array);
      this.live = many(Uint8Array); // a photo with a clip: a Live Photo
      this.latitude = many(Float64Array).fill(NaN);
      this.longitude = many(Float64Array).fill(NaN);
      this.names = new Array(count); // of files, shortened (see `name`)
      this.texts = []; // each piece's captions, and after a `|` other texts, as searched: a line for each photo
      this.marks = []; // the original fingerprints, 16 letters each, a string for each piece
      this.starts = []; // the row each piece begins at
      this.who = new Many(count); // people
      this.tags = new Many(count);
      this.folders = new Values();
      this.places = new Values((place) => place.join("\n")); // [country, state, city, sublocation]
      this.cameras = new Values((camera) => camera.join("\n")); // [make, model]
      this.events = new Values();
      this.people = new Values();
      this.paths = new Values(); // tags: `Places|Portugal|Lisbon`
      this.long = new Map(); // row -> its thumbnail's path, where the photo's name was too long for it
      this.byDate = null;
      this.persons = null; // which names are one person (`people.js`)
    }

    /** Take in one piece of the index (qfoto's `index.py` writes them). */
    add(piece) {
      const from = this.count;
      const n = piece.n;
      let row = from;
      for (const [first, many] of piece.ids) for (let k = 0; k < many; k++) this.id[row++] = first + k;
      this.date.set(piece.date, from);
      const numbered = (column, values, known) => {
        const places = values.map((value) => known.of(value));
        return (given, to) => {
          for (let k = 0; k < n; k++) to[from + k] = given[k] < 0 ? -1 : places[given[k]];
        };
      };
      numbered("folder", piece.folders, this.folders)(piece.folder, this.folder);
      numbered("place", piece.places, this.places)(piece.place, this.place);
      numbered("camera", piece.cameras, this.cameras)(piece.camera, this.camera);
      numbered("event", piece.events, this.events)(piece.event, this.event);
      for (let k = 0; k < n; k++) {
        this.shape[from + k] = piece.shape[k] / 1000 || 4 / 3;
        this.names[from + k] = piece.name[k];
      }
      this.texts.push(piece.text);
      for (const k of piece.videos) this.video[from + k] = 1;
      for (const k of piece.live) this.live[from + k] = 1;
      for (let k = 0; k < piece.long.length; k += 2) this.long.set(from + piece.long[k], piece.long[k + 1]);
      for (let k = 0; k < piece.at.length; k += 3) {
        this.latitude[from + piece.at[k]] = piece.at[k + 1] / 1e5;
        this.longitude[from + piece.at[k]] = piece.at[k + 2] / 1e5;
      }
      this.who.add(from, piece.people, piece.who, piece.names.map((name) => this.people.of(name)));
      this.tags.add(from, piece.tags, piece.tag, piece.paths.map((path) => this.paths.of(path)));
      this.marks.push(piece.mark);
      this.starts.push(from);
      this.count += n;
    }

    /** All pieces are in: put the photos in order, the newest first; within one second by name. */
    finish() {
      const { count, date, names } = this;
      // Sorting plain numbers is ten times quicker than comparing photos. A number of 64 bits holds
      // both the date (39 bits) and the row (25), and is written here as two halves.
      const numbers = new BigUint64Array(count);
      const halves = new Uint32Array(numbers.buffer);
      for (let row = 0; row < count; row++) {
        const day = Math.floor(date[row] / 1e6);
        const time = date[row] - day * 1e6;
        const days = (Math.floor(day / 1e4) * 13 + (Math.floor(day / 100) % 100)) * 32 + (day % 100);
        const moment = ((days * 32 + Math.floor(time / 1e4)) * 64 + (Math.floor(time / 100) % 100)) * 64 + (time % 100);
        halves[2 * row] = (moment % 128) * 2 ** 25 + row;
        halves[2 * row + 1] = Math.floor(moment / 128);
      }
      numbers.sort();
      const rows = new Uint32Array(count);
      for (let k = 0; k < count; k++) rows[k] = halves[2 * (count - 1 - k)] % 2 ** 25;
      for (let from = 0, to; from < count; from = to) {
        for (to = from + 1; to < count && date[rows[to]] === date[rows[from]]; ) to++;
        if (to - from > 1) rows.subarray(from, to).sort((a, b) => (names[a] < names[b] ? 1 : names[a] > names[b] ? -1 : b - a));
      }
      this.byDate = rows;
      return this;
    }

    /** A file's name. The index leaves out a date that the name only repeats. */
    name(row) {
      const name = this.names[row];
      if (name.charCodeAt(0) !== 47) return name;
      const d = String(this.date[row]);
      return `(${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}) ${d.slice(8, 10)}-${d.slice(10, 12)}-${d.slice(12)} [${name.slice(1)}`;
    }

    /** Where a photo is in the Master Folder. */
    path(row) {
      const folder = this.folders.list[this.folder[row]];
      return folder ? `${folder}/${this.name(row)}` : this.name(row);
    }

    /** Where its thumbnails are, below the folder of their size. */
    thumbnail(row) {
      return this.long.get(row) || `${this.path(row)}.jpg`;
    }

    /** A photo's lasting name: the first 16 letters of its original fingerprint. */
    mark(row) {
      let piece = this.starts.length - 1;
      while (this.starts[piece] > row) piece--;
      const at = (row - this.starts[piece]) * 16;
      return this.marks[piece].slice(at, at + 16);
    }

    /** The photo of a lasting name, of 16 letters or more; -1 when it is not here. When several
     * share it, the one that came first. */
    find(mark) {
      const wanted = String(mark).slice(0, 16).toLowerCase();
      if (!/^[0-9a-f]{16}$/.test(wanted)) return -1;
      let found = -1;
      this.marks.forEach((marks, piece) => {
        for (let at = marks.indexOf(wanted); at >= 0; at = marks.indexOf(wanted, at + 1)) {
          if (at % 16) continue;
          const row = this.starts[piece] + at / 16;
          if (found < 0 || this.id[row] < this.id[found]) found = row;
        }
      });
      return found;
    }
  }

  /** A column where a photo may have many values: how far each goes, and the values in one list. */
  class Many {
    constructor(count) {
      this.start = new Uint32Array(count + 1);
      this.values = new Uint32Array(count);
    }
    add(from, counts, given, places) {
      let at = this.start[from];
      while (at + given.length > this.values.length) {
        const more = new Uint32Array(this.values.length * 2 + 16);
        more.set(this.values);
        this.values = more;
      }
      for (let k = 0; k < given.length; k++) this.values[at + k] = places[given[k]];
      for (let k = 0; k < counts.length; k++) this.start[from + k + 1] = at += counts[k];
    }
    of(row) {
      return this.values.subarray(this.start[row], this.start[row + 1]);
    }
    /** The row of each value. */
    get rows() {
      if (this.owner) return this.owner;
      const { start } = this;
      this.owner = new Uint32Array(start[start.length - 1]);
      for (let row = 0; row + 1 < start.length; row++) this.owner.fill(row, start[row], start[row + 1]);
      return this.owner;
    }
  }

  qfoto.Store = Store;
})(typeof window === "undefined" ? globalThis : window);
