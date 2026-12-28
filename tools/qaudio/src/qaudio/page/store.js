// Everything the page knows about a vault, in columns: everyone, the albums, and the pieces of the
// index joined. A name, an album and a recording are each a number from 0 here, their place.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const ROLES = ["artist", "guest", "composer", "show", "station", "host"]; // (as in qaudio's `index.py`)
  const OTHERS = ["album_artist", "lyricist", "arranger", "conductor", "performer", "remixer", "producer", "engineer", "cast", "writer", "director"];
  const MARK = 16;
  const COMPILATION = /\bcompilation\b/; // among what the tags say an album is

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

  /** Which rows belong to each of `count` things: `owner(k, put)` says it for the k-th row of `rows`. */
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

  class Store {
    /** `said`: the vault's manifest. `folder`: where it is, seen from the page; nothing when the page is its own. */
    constructor(said, folder = "") {
      Object.assign(this, { said, folder, base: folder && `${qaudio.address(folder)}/` });
      const count = said.count;
      const many = (Kind) => new Kind(count);
      this.count = 0; // grows as pieces arrive
      this.whole = false; // whether all have
      this.id = many(Int32Array);
      this.album = many(Int32Array); // -1 for none
      this.disc = many(Uint8Array);
      this.track = many(Uint16Array);
      this.date = many(Int32Array); // 19420617; zeros for what is not known; 0 for no date
      this.length = many(Float32Array); // seconds
      this.genre = many(Int32Array);
      this.kind = many(Uint8Array);
      this.loud = many(Float32Array); // LUFS; 0 for not known
      this.peak = many(Float32Array); // dBFS
      this.added = many(Int32Array); // the day it came into the vault
      this.plays = many(Uint32Array); // how often it was played
      this.last = many(Uint32Array); // when last, in minutes since 2000; 0 for never
      this.stars = many(Float32Array); // 0 for none
      this.heard = many(Uint32Array); // when an episode was heard to its end, in minutes too; 0 for not yet
      this.place = many(Uint32Array); // the second to go on at
      this.left = many(Uint32Array); // when it was left there
      this.before = []; // flat: a row, and when it was played before the last time
      this.told = new Set(); // which of these there is anything of: "plays", "last" ...
      this.partsOf = new Uint32Array(count + 1); // where each one's parts begin
      this.parts = new Uint32Array(count); // a name's place * 8 + a role
      this.genres = new Values(); // `["Jazz", "Folk"]`
      this.kinds = new Values();
      this.titles = []; // each piece's titles, a line for each; split when they are asked for
      this.texts = []; // the same as they are searched
      this.files = [];
      this.marks = []; // the fingerprints, 16 letters each
      this.starts = []; // the row each piece begins at
      this.folders = new Map(); // row -> its folder, where that is not its album's
      this.covers = new Map(); // row -> its cover, where that is not its album's
      this.playable = new Map(); // row -> a copy that browsers can play
      this.others = new Map(); // a piece's place -> the credits of everyone else in it
      this.order = new Uint32Array(0); // every row: by artist, year, album and track, or by show and date
    }

    // --- taking in what the files hold ---

    setNames(said) {
      const ids = numbers(said.ids);
      const at = places(ids);
      const name = said.name ? said.name.split("\n") : [];
      this.names = {
        count: ids.length, name, sort: said.sort.split("\n").map((sort, k) => sort || name[k]), songs: said.songs, albums: said.albums,
        rank: said.rank, ids, at, links: new Map(Object.entries(said.links).map(([id, links]) => [Number(id), links])),
        picture: new Map(Object.entries(said.pictures).map(([id, picture]) => [at(id), picture])),
        stands: new Map(Object.entries(said.stands ?? {}).map(([id, cover]) => [at(id), cover])), // the cover of an album of theirs that is not here
      };
      this.keys = null;
    }

    setAlbums(said) {
      const ids = numbers(said.ids);
      const count = ids.length;
      const { names } = this;
      this.albums = {
        count, title: count ? said.title.split("\n") : [], rank: said.rank, year: said.year, discs: said.discs,
        of: said.of.map((id) => (id > 0 ? names.at(id) : id - 1)), // a name's place; -1: of many artists; -2: not known
        cover: said.cover.map((place) => said.covers[place] ?? ""), folder: said.folder.split("\n"), loud: said.loud.map((one) => one / 10),
        kind: said.kind.map((place) => said.kinds[place] ?? ""), ids, at: places(ids),
      };
      const every = Uint32Array.from({ length: count }, (_, place) => place);
      let sorted = by(every, said.rank, count);
      sorted = by(sorted, said.year, 9999);
      this.albums.order = by(sorted, this.albums.of.map((of) => this.rankOf(of)), names.count + 1); // by artist and year
      this.albums.by = new Groups(names.count, this.albums.order, (album, put) => this.albums.of[album] >= 0 && put(this.albums.of[album]));
    }

    /** A name's place in the alphabet, from 0; those of many artists after all, and then unknown ones. */
    rankOf(name) {
      return name >= 0 ? this.names.rank[name] : this.names.count - 1 - name;
    }

    /** Take in one piece of the index. */
    add(piece) {
      const from = this.count;
      const { n } = piece;
      const { names, albums } = this;
      this.id.set(numbers(piece.ids), from);
      this.disc.set(piece.disc, from);
      this.track.set(piece.track, from);
      this.date.set(piece.date, from);
      const genres = piece.genres.map((value) => this.genres.of(value));
      const kinds = piece.kinds.map((value) => this.kinds.of(value));
      let at = this.partsOf[from];
      while (at + piece.who.length > this.parts.length) {
        const more = new Uint32Array(this.parts.length * 2 + 16);
        more.set(this.parts);
        this.parts = more;
      }
      for (let k = 0; k < piece.who.length; k++) this.parts[at + k] = names.at(piece.who[k] >> 3) * 8 + (piece.who[k] & 7);
      for (let k = 0; k < n; k++) {
        const row = from + k;
        this.album[row] = piece.album[k] ? albums.at(piece.album[k]) : -1;
        this.length[row] = piece.length[k] / 10;
        this.genre[row] = genres[piece.genre[k]];
        this.kind[row] = kinds[piece.kind[k]];
        this.loud[row] = piece.loud[k] / 10;
        this.peak[row] = piece.peak[k] / 10;
        this.added[row] = piece.days[piece.added[k]];
        this.partsOf[row + 1] = at += piece.parts[k];
      }
      for (let k = 0; k < piece.folderOf.length; k += 2) this.folders.set(from + piece.folderOf[k], piece.folders[piece.folderOf[k + 1]]);
      for (let k = 0; k < piece.coverOf.length; k += 2) this.covers.set(from + piece.coverOf[k], piece.coverOf[k + 1]);
      for (let k = 0; k < piece.playable.length; k += 2) this.playable.set(from + piece.playable[k], piece.playable[k + 1]);
      this.titles.push(piece.title);
      this.texts.push(piece.text);
      this.files.push(piece.file);
      this.marks.push(piece.mark);
      this.starts.push(from);
      this.count += n;
    }

    /** Take in what everyone else did on the recordings of the k-th piece. */
    addCredits(k, { parts, who, detailOf, details }) {
      const starts = new Uint32Array(parts.length + 1);
      parts.forEach((many, row) => (starts[row + 1] = starts[row] + many));
      const said = new Map();
      for (let n = 0; n < detailOf.length; n += 2) said.set(detailOf[n], details[detailOf[n + 1]]);
      this.others.set(k, { starts, details: said, who: Uint32Array.from(who, (one) => this.names.at(one >> 4) * 16 + (one & 15)) });
    }

    /** Take in what was done with the recordings of the k-th piece. */
    addListening(k, said) {
      const from = this.starts[k];
      for (const [name, values] of Object.entries(said)) {
        this.told.add(name);
        if (name === "before") values.forEach((one, at) => this.before.push(at % 2 ? one : from + one));
        else this[name].set(name === "stars" ? values.map((stars) => stars / 10) : values, from);
      }
    }

    /** One was played just now, or at that minute. `counts`: the vault has it as one play more. */
    playedAt(row, minute = qaudio.minutes(), counts = false) {
      if (counts) {
        this.plays[row] += 1;
        this.told.add("plays");
        this.sorts?.delete("plays");
      }
      if (minute <= this.last[row]) return;
      if (this.last[row]) this.before.push(row, this.last[row]);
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

    /** All pieces are in: put them in order, and find what belongs together. */
    finish() {
      const { count, names, albums } = this;
      let rows = Uint32Array.from({ length: count }, (_, row) => row);
      rows = by(rows, this.track, 65535);
      rows = by(rows, this.disc, 255);
      if (this.said.centre === "show") rows = by(rows, ranks(Float64Array.from(this.date, (date) => date || Infinity)), count); // (those without a date last)
      else {
        // an artist's albums by year, then their songs without an album
        const place = new Int32Array(albums.count + 1);
        albums.order.forEach((album, k) => (place[album] = k));
        place[albums.count] = albums.count;
        rows = by(rows, this.album.map((album) => place[album < 0 ? albums.count : album]), albums.count);
      }
      this.centre = new Int32Array(count).map((_, row) => this.centreOf(row));
      this.order = by(rows, this.centre.map((name) => this.rankOf(name)), names.count + 1);
      if (this.said.centre === "show") this.orderByTitle();
      this.inAlbum = new Groups(albums.count, this.order, (row, put) => this.album[row] >= 0 && put(this.album[row]));
      this.whole = true;
      return this;
    }

    /** The episodes of a show that have one date, or none, in the order of their titles. */
    orderByTitle() {
      const { order, centre, date } = this;
      for (let from = 0, to = 1; to <= order.length; to++) {
        if (to < order.length && centre[order[to]] === centre[order[from]] && date[order[to]] === date[order[from]]) continue;
        if (to - from > 1) {
          const texts = Array.from(order.subarray(from, to), (row) => [this.text(row), row]);
          texts.sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)).forEach(([, row], k) => (order[from + k] = row));
        }
        from = to;
      }
    }

    /** Whose place a recording has in the order of all: its album's artist, its own, or its show. */
    centreOf(row) {
      const role = this.said.centre === "show" ? 3 : 0;
      const album = this.album[row];
      if (!role && album >= 0 && this.albums.of[album] > -2) return this.albums.of[album];
      for (let k = this.partsOf[row]; k < this.partsOf[row + 1]; k++) if (this.parts[k] % 8 === role) return this.parts[k] >> 3;
      return -2;
    }

    // --- one recording ---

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

    title(row) {
      return this.line(this.titles, row);
    }

    /** Its title as it is searched and sorted. */
    text(row) {
      return qaudio.words(this.title(row)) || this.title(row);
    }

    /** Where its file is in the vault. */
    /** The pages about someone that `names.yaml` names, as the browser finds them. */
    pages(name) {
      return (this.names.links.get(this.names.ids[name]) ?? []).map((link) => qaudio.elsewhere(link, this.base)).filter(Boolean);
    }

    /** The way back to what the vault is part of: `{ name, link }`, or nothing. */
    get back() {
      const { back } = this.said;
      const link = back && qaudio.elsewhere(back.link, this.base);
      return link ? { name: back.name, link } : null;
    }

    path(row) {
      const folder = this.folders.get(row) ?? this.albums.folder[this.album[row]] ?? "";
      const file = this.line(this.files, row).replace("\t", () => this.title(row));
      return folder ? `${folder}/${file}` : file;
    }

    /** Where the browser finds what it can play. */
    sound(row) {
      return this.base + qaudio.address(this.playable.get(row) ?? this.path(row));
    }

    /** By how much to turn it up or down, so that everything is as loud as the vault's setting; `together`: with
     *  its album, whose quiet songs stay quiet. 1 as long as it was not measured. */
    gain(row, together = false) {
      const album = together && this.albums.loud[this.album[row]];
      const loud = album || this.loud[row];
      if (!loud) return 1;
      const peak = album ? this.inAlbum.of(this.album[row]).reduce((most, one) => Math.max(most, this.peak[one]), -99) : this.peak[row]; // (all of it is turned by the same)
      return 10 ** (Math.min(this.said.loudness - loud, -1 - peak) / 20);
    }

    cover(row) {
      return (this.covers.get(row) ?? this.albums.cover[this.album[row]]) || this.ofShow(row);
    }

    /** The picture of an episode's show. */
    ofShow(row) {
      if (this.said.centre !== "show") return "";
      const [show] = this.who(row, "show");
      return this.names.picture.get(show) ?? this.names.stands.get(show) ?? "";
    }

    /** The address of a picture: `s` for small, `l` for large; nothing without one. */
    picture(cover, size = "s") {
      return cover && `${this.base}.qaudio/covers/${cover}-${size}.jpg`;
    }

    /** The names that have a part in it, as `{ name, role }`; `role` alone gives their places. */
    who(row, role) {
      const found = [];
      for (let k = this.partsOf[row]; k < this.partsOf[row + 1]; k++) {
        const one = { name: this.parts[k] >> 3, role: ROLES[this.parts[k] % 8] };
        if (!role) found.push(one);
        else if (one.role === role) found.push(one.name);
      }
      return found;
    }

    /** Everyone with a part in it, as `{ name, role, detail }`. */
    credits(row) {
      const piece = this.piece(row);
      const others = this.others.get(piece);
      const found = this.who(row);
      if (!others) return found;
      const at = row - this.starts[piece];
      for (let k = others.starts[at]; k < others.starts[at + 1]; k++) found.push({ name: others.who[k] >> 4, role: OTHERS[others.who[k] & 15], detail: others.details.get(k) });
      return found;
    }

    /** Call `each(row, name, role, detail)` for the credits of everyone else, in the whole vault. */
    everyCredit(each) {
      for (const [piece, { starts, who, details }] of this.others) {
        for (let row = 0; row + 1 < starts.length; row++) {
          for (let k = starts[row]; k < starts[row + 1]; k++) each(this.starts[piece] + row, who[k] >> 4, OTHERS[who[k] & 15], details.get(k));
        }
      }
    }

    /** A recording's lasting name: the first 16 letters of its fingerprint. */
    mark(row) {
      const piece = this.piece(row);
      const at = (row - this.starts[piece]) * MARK;
      return this.marks[piece].slice(at, at + MARK);
    }

    /** The recordings of many lasting names at once; undefined for those that are not here. */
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

    /** The recording of a lasting name, of 16 letters or more; -1 when it is not here. */
    find(mark) {
      const wanted = String(mark).slice(0, MARK).toLowerCase();
      if (!/^[0-9a-f]{16}$/.test(wanted)) return -1;
      for (const [piece, marks] of this.marks.entries()) {
        for (let at = marks.indexOf(wanted); at >= 0; at = marks.indexOf(wanted, at + 1)) if (at % MARK === 0) return this.starts[piece] + at / MARK;
      }
      return -1;
    }

    // --- everyone and the albums ---

    /** Someone by name, however it is written; -1 when nobody here has it. */
    named(name) {
      if (!this.keys) {
        this.keys = new Map(this.names.name.map((one, place) => [qaudio.key(one), place]));
        this.exact = new Map(this.names.name.map((one, place) => [one, place]));
      }
      return this.exact.get(name) ?? this.keys.get(qaudio.key(name)) ?? -1;
    }

    /** The albums by their titles as titles are compared. */
    get byTitle() {
      if (!this.sameTitle) {
        this.sameTitle = new Map();
        this.albums.title.forEach((title, album) => {
          const key = qaudio.key(title);
          if (this.sameTitle.has(key)) this.sameTitle.get(key).push(album);
          else this.sameTitle.set(key, [album]);
        });
      }
      return this.sameTitle;
    }

    /** An album by its title, and by whose it is and its year if that is said; -1 when it is not here. */
    titled(title, artist, year) {
      const same = this.byTitle.get(qaudio.key(title)) ?? [];
      const of = artist === undefined ? undefined : this.named(artist);
      const theirs = of === undefined ? same : same.filter((album) => this.albums.of[album] === of || qaudio.key(this.owner(album)) === qaudio.key(artist));
      return theirs.find((album) => String(this.albums.year[album]) === String(year)) ?? theirs[0] ?? -1;
    }

    /** What an album's address says: enough to tell it from every other. */
    nameOf(album) {
      const { title, of, year } = this.albums;
      const theirs = this.byTitle.get(qaudio.key(title[album])).filter((other) => of[other] === of[album]);
      return { album: title[album], artist: this.owner(album) || undefined, year: theirs.length > 1 && year[album] ? year[album] : undefined };
    }

    /** What `about.md` says of someone (`names`) or of an album (`albums`), or a promise of it; nothing without one. */
    known(part, place) {
      const id = this[part].ids[place];
      const piece = Math.floor(id / this.said.together);
      this.read ??= Object.fromEntries(Object.entries(this.said.about).map(([part, pieces]) => [part, new Map(pieces)]));
      const mark = this.read[part].get(piece);
      if (typeof mark !== "string") return mark instanceof Promise ? mark.then((all) => all[id]) : mark?.[id];
      const coming = qaudio.load(`${this.base}.qaudio/page/data/about/${part}-${piece}.js?${mark}`);
      this.read[part].set(piece, coming);
      return coming.then((all) => (this.read[part].set(piece, all), all[id]));
    }

    /** Someone has another picture, or albums of theirs have other covers: `covers`: [[an album's id, its cover] …]. */
    setPictures(name, { picture, stands, covers = [] }) {
      if (picture) this.names.picture.set(name, picture);
      if (stands) this.names.stands.set(name, stands);
      this.stands = undefined;
      const places = new Map(covers);
      if (places.size) this.albums.ids.forEach((id, place) => places.has(id) && (this.albums.cover[place] = places.get(id)));
    }

    /** Other texts are there now: `{ names: [[piece, its mark] …], albums }`. What did not change is not read again. */
    setAbout(about) {
      for (const [part, pieces] of Object.entries(about)) {
        const before = new Map(this.said.about[part]);
        const read = this.read?.[part];
        if (read) this.read[part] = new Map(pieces.map(([piece, mark]) => [piece, before.get(piece) === mark ? read.get(piece) : mark]));
      }
      this.said.about = about;
    }

    /** Someone's picture; without one, a cover that stands for them, or their letters. */
    portrait(name, more = "") {
      const own = this.names.picture.get(name);
      if (own) return qaudio.picture(this.picture(own, more.startsWith(".large") ? "l" : "s"), this.names.name[name], `${more}.portrait`);
      const cover = this.standsFor(name);
      return qaudio.picture(cover && this.picture(cover, more ? "l" : "s"), this.names.name[name], more);
    }

    /** The cover of an album of theirs, here or looked up; else of a recording that they are on. Never that of a compilation;
     * but one of their own songs alone will do for someone who has no other album. For a show, the picture that most of its
     * files have. "" without any. */
    standsFor(name) {
      if (this.said.centre === "show" && this.names.stands.has(name)) return this.names.stands.get(name);
      const { cover, kind, of } = this.albums;
      const own = this.albums.by.of(name).filter((one) => cover[one]);
      const album = own.find((one) => !COMPILATION.test(kind[one])) ?? own[0];
      if (album !== undefined) return cover[album];
      if (this.names.stands.has(name) || !this.whole) return this.names.stands.get(name) ?? "";
      this.stands ??= new Map(); // (some are on thousands without one)
      if (!this.stands.has(name)) {
        const fine = (row) => this.cover(row) && (this.album[row] < 0 || (of[this.album[row]] >= 0 && !COMPILATION.test(kind[this.album[row]])));
        this.stands.set(name, this.cover(this.of(name).find(fine)) ?? "");
      }
      return this.stands.get(name);
    }

    /** The episodes of a show, by date. */
    episodes(show) {
      this.shows ??= new Groups(this.names.count, this.order, (row, put) => this.centre[row] >= 0 && put(this.centre[row]));
      return this.shows.of(show);
    }

    /** Everyone in the centre, in the order of the alphabet: who has an album or recordings of their own. */
    centred() {
      const { count, rank, songs, albums } = this.names;
      const all = Uint32Array.from({ length: count }, (_, place) => place).filter((place) => songs[place] || albums[place]);
      return by(all, rank, count);
    }

    /** Whose an album is, in words. */
    owner(album) {
      const of = this.albums.of[album];
      return of >= 0 ? this.names.name[of] : of === -1 ? "Various Artists" : "";
    }

    /** What someone made or was a guest on: every row, in the order of all. */
    of(name) {
      if (!this.names.count) return new Uint32Array(0);
      this.byName ??= new Groups(this.names.count, this.order, (row, put) => {
        for (let k = this.partsOf[row]; k < this.partsOf[row + 1]; k++) if (this.parts[k] % 8 < 2 || this.parts[k] % 8 === 3) put(this.parts[k] >> 3);
      });
      return this.byName.of(name);
    }
  }

  /** The place of each value among the different ones there are, smallest first. */
  function ranks(values) {
    const sorted = [...new Set(values)].sort((a, b) => a - b);
    const rank = new Map(sorted.map((value, k) => [value, k]));
    return Uint32Array.from(values, (value) => rank.get(value));
  }

  Object.assign(qaudio, { Store, Groups, ROLES, OTHERS });
  Object.assign(Store, { by, ranks });
})(typeof window === "undefined" ? globalThis : window);
