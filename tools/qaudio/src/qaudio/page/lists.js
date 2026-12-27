// The playlists: those of the vault, which are files in `Playlists/`, and those made or changed in this
// page. From a folder a page cannot write files: what is made here is kept by the browser, until its
// file is in `Playlists/` and was found there.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const APP = "https://github.com/tonyknight/qaudio"; // (as in qaudio's `playlists.py`)
  const plain = (title) => qaudio.fold(title).trim();

  /** What one says, to see whether two are the same. */
  const said = ({ note, query, sort, items }) => JSON.stringify([note ?? "", query ?? "", sort ?? "", items]);

  class Lists {
    /** `there`: the vault's, as `playlists.js` has them. `kept`: those of this browser, as `keep` was given them. */
    constructor(store, there, kept, keep, service = null) {
      Object.assign(this, { store, keep, service, search: null, changed: () => {} });
      this.setThere(there);
      const marks = (kept ?? []).flatMap(({ items }) => items.filter((one) => typeof one === "string"));
      const found = new Map(store.findAll(marks).map((row, k) => [marks[k], row]));
      this.own = (kept ?? []).map(({ items, ...more }) => ({ ...more, own: true, items: items.map((one) => found.get(one) ?? (typeof one === "string" ? { mark: one } : one)) }));
      if (this.settle()) this.written();
    }

    /** Take in those of the vault, as `playlists.js` has them. */
    setThere(there) {
      const { store } = this;
      const wanted = new Set(there.flatMap(({ of }) => of.filter((id) => id >= 0)));
      const rows = new Map();
      if (wanted.size) store.id.forEach((id, row) => wanted.has(id) && rows.set(id, row));
      const titles = new Set();
      this.there = there.map(({ of, lost, title, ...more }) => {
        let name = title;
        for (let k = 2; titles.has(plain(name)); k++) name = `${title} (${k})`;
        titles.add(plain(name));
        return { ...more, title: name, items: of.map((id) => (id < 0 ? entry(lost[-1 - id]) : (rows.get(id) ?? { title: "?" }))) };
      });
    }

    /** What was saved, and is in the vault since, needs no copy here any more. Whether there was one. */
    settle() {
      const before = this.own.length;
      this.own = this.own.filter((one) => {
        const same = this.there.find((other) => plain(other.title) === plain(one.title));
        return !same || said(same) !== said(one);
      });
      return before !== this.own.length;
    }

    // --- with the service ---

    /** What the vault is to have: each as it is sent, with the list it is of. */
    unsent() {
      return this.own.map((list) => ({ list, said: { ...this.saying(list), ...(list.file && { file: list.file, mark: list.mark }) } }));
    }

    saying({ title, note, query, sort, items }) {
      return { title, note: note ?? "", ...(query ? { query, sort: sort ?? "" } : { items: items.map((one) => this.sent(one)) }) };
    }

    sent(item) {
      if (typeof item === "number") return this.store.mark(item);
      return item.mark ?? entry([item.title, item.creator, item.album]);
    }

    /** The vault has them. `there`: all it has, if that is something else than before; `sent`: what was sent; `refused`: what of it was not
     * taken, as somebody changed the file: that of the vault stands then. */
    kept(there, sent, refused) {
      const before = this.shown();
      if (there) this.setThere(there);
      const wrong = new Set(refused.map(({ title }) => title));
      const settled = new Set();
      for (const { list, said } of sent) {
        const now = this.there.find((one) => plain(one.title) === plain(said.title));
        const { file, mark, ...was } = said;
        if (wrong.has(said.title) || wrong.has("") || JSON.stringify(this.saying(list)) === JSON.stringify(was)) settled.add(list);
        if (now && list.dropped) this.takeAway(now); // (it was deleted while it was on its way)
        else if (now) Object.assign(list, { file: now.file, mark: now.mark }); // (it is another one again: that is sent next)
      }
      this.own = this.own.filter((one) => !settled.has(one));
      this.written();
      if (before !== this.shown()) this.changed();
    }

    /** All that is seen of them. */
    shown() {
      return JSON.stringify(this.all.map((list) => [list.title, said(list)]));
    }

    /** Take one of the vault away. */
    takeAway(list) {
      this.there = this.there.filter(({ file }) => file !== list.file);
      this.service.gone(list.file, list.mark);
    }

    /** All of them by their titles; one that was changed here stands for that of the vault. */
    get all() {
      const here = new Set(this.own.map(({ title }) => plain(title)));
      const files = new Set(this.own.map(({ file }) => file).filter(Boolean)); // (with the service one may have another title)
      const order = new Intl.Collator("en", { numeric: true, sensitivity: "base" });
      return [...this.own, ...this.there.filter(({ title, file }) => !here.has(plain(title)) && !files.has(file))].sort((a, b) => order.compare(a.title, b.title));
    }

    named(title) {
      return this.all.find((one) => plain(one.title) === plain(title));
    }

    /** That of the vault which one made here stands for. */
    beneath(list) {
      return list.own && this.there.find(({ title }) => plain(title) === plain(list.title));
    }

    /** What is wrong with its query, which someone may have written by hand; nothing where it can be read. */
    wrong(list) {
      try {
        if (list.query) qaudio.query.parse(list.query);
      } catch (error) {
        if (error instanceof qaudio.QueryError) return error.message;
        throw error;
      }
    }

    /** The recordings, in its order. One that keeps itself up to date asks its query, and has none where that cannot be read. */
    rows(list) {
      if (!list.query) return Uint32Array.from(list.items.filter((one) => typeof one === "number"));
      if (this.asking?.has(list) || this.wrong(list)) return new Uint32Array(0); // (it asks for itself)
      this.asking = new Set([...(this.asking ?? []), list]);
      try {
        return qaudio.sort.sorted(this.store, this.search.find(qaudio.query.parse(list.query)), list.sort);
      } finally {
        this.asking.delete(list);
      }
    }

    /** How many recordings are on it; nothing where its query cannot be read. */
    count(list) {
      if (!list.query) return list.items.filter((one) => typeof one === "number").length;
      return this.wrong(list) ? undefined : this.search.find(qaudio.query.parse(list.query)).length;
    }

    /** What is on it and not in the vault. */
    lost(list) {
      return list.items.filter((one) => typeof one !== "number");
    }

    /** The recordings of all that are called so, or whose names have these words. */
    of(title) {
      const [name, words] = [plain(title), qaudio.words(title)];
      const same = this.all.filter((one) => plain(one.title) === name);
      return (same.length ? same : this.all.filter((one) => words && `${qaudio.words(one.title)}`.includes(words))).map((list) => this.rows(list));
    }

    // --- made and changed here ---

    /** A title nobody has. */
    free(title) {
      let name = title;
      for (let k = 2; this.named(name); k++) name = `${title} ${k}`;
      return name;
    }

    make(title, { rows = [], query, sort } = {}) {
      const list = { title: this.free(title), note: "", ...(query && { query }), ...(sort && { sort }), items: Array.from(rows), own: true };
      this.own.push(list);
      this.done();
      return list;
    }

    /** The one that is meant now: with the service, that of the vault takes the place of the one made here once it is written. */
    current(list) {
      if (this.own.includes(list) || this.there.includes(list)) return list;
      return this.all.find(({ file }) => file && file === list.file) ?? this.named(list.title) ?? list;
    }

    /** One that can be changed: itself, or a copy that stands for that of the vault. */
    mine(list) {
      list = this.current(list);
      if (list.own) return list;
      const copy = { ...list, items: [...list.items], own: true };
      this.own.push(copy);
      return copy;
    }

    add(list, rows) {
      this.mine(list).items.push(...rows);
      this.done();
    }

    /** Where the k-th recording is among all entries. */
    place(list, k) {
      let at = -1;
      for (let left = k; left >= 0; left--) do at++; while (at < list.items.length && typeof list.items[at] !== "number");
      return at;
    }

    remove(list, places) {
      const gone = new Set(places.map((k) => this.place(list, k)));
      const mine = this.mine(list);
      mine.items = mine.items.filter((_, k) => !gone.has(k));
      this.done();
    }

    /** Take an entry that is not in the vault off the list. */
    removeLost(list, entry) {
      const at = list.items.indexOf(entry);
      this.mine(list).items.splice(at, 1);
      this.done();
    }

    move(list, from, to) {
      const [at, next] = [this.place(list, from), this.place(list, to)];
      const { items } = this.mine(list);
      items.splice(next, 0, ...items.splice(at, 1));
      this.done();
    }

    /** Another title or note. From a folder that of the vault keeps its title: one of another title is another file. */
    describe(list, { title = list.title, note = list.note }) {
      const mine = this.mine(list);
      const other = plain(title) !== plain(mine.title);
      mine.title = other ? this.free(title) : title;
      if (other && !this.service) delete mine.file;
      mine.note = note.split(/\s+/).join(" ").trim(); // (as the vault reads it)
      this.done();
      return mine;
    }

    /** Forget what was made here; that of the vault, if there is one, stands again. With the service, take it away for good. */
    drop(list) {
      list = this.current(list);
      this.own = this.own.filter((one) => one !== list);
      if (this.service) list.dropped = true;
      if (this.service && list.file) this.takeAway(list);
      this.done();
    }

    done() {
      this.written();
      this.changed();
    }

    written() {
      const { store } = this;
      this.keep(this.own.map(({ own, items, ...more }) => ({ ...more, items: items.map((one) => (typeof one === "number" ? store.mark(one) : (one.mark ?? one))) })));
    }

    // --- its file ---

    /** The file, as JSPF: `{ name, text }`. A line for each song, so that a person can read and change it. */
    file(list) {
      const { store } = this;
      const { names, albums } = store;
      const one = (item) => {
        if (typeof item !== "number") return item.mark ? { title: "?", identifier: `qaudio:${item.mark}` } : item;
        const by = ["artist", "show"].flatMap((role) => store.who(item, role)).map((name) => names.name[name]).join(", ");
        const album = store.album[item] >= 0 && albums.title[store.album[item]];
        const location = `../${store.path(item).split("/").map(encodeURIComponent).join("/")}`;
        return { title: store.title(item), ...(by && { creator: by }), ...(album && { album }), duration: Math.round(store.length[item] * 1000), location, identifier: `qaudio:${store.mark(item)}` };
      };
      const head = { title: list.title, ...(list.creator && { creator: list.creator }), ...(list.note && { annotation: list.note }) };
      if (list.query) head.extension = { [APP]: [{ query: list.query, ...(list.sort && { sort: list.sort }) }] };
      const lines = Object.entries(head).map(([name, value]) => `  ${JSON.stringify(name)}: ${JSON.stringify(value)}`);
      if (!list.query) lines.push(`  "track": [\n${list.items.map((item) => `    ${JSON.stringify(one(item))}`).join(",\n")}\n  ]`);
      const name = list.file?.split("/").pop() ?? `${list.title.replace(/\s*:\s+/g, " - ").replace(/[/\\|:]/g, "-").replace(/"/g, "'").replace(/[?*<>]/g, "").replace(/^\.+|[. ]+$/g, "").trim() || "Playlist"}.json`;
      return { name, text: `{"playlist": {\n${lines.join(",\n")}\n}}\n` };
    }
  }

  /** An entry that is not in the vault, as the file says it. */
  function entry([title, creator, album]) {
    return { title, ...(creator && { creator }), ...(album && { album }) };
  }

  /** Hand a file to the person, as the browser does with a download. */
  qaudio.download = (name, text) => {
    const address = URL.createObjectURL(new Blob([text], { type: "application/json" }));
    const link = qaudio.make("a", { href: address, download: name, hidden: true });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(address), 60000);
  };

  qaudio.Lists = Lists;
})(typeof window === "undefined" ? globalThis : window);
