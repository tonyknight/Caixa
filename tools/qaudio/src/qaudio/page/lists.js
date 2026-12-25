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
    constructor(store, there, kept, keep) {
      Object.assign(this, { store, keep, search: null, changed: () => {} });
      const wanted = new Set(there.flatMap(({ of }) => of.filter((id) => id >= 0)));
      const rows = new Map();
      if (wanted.size) store.id.forEach((id, row) => wanted.has(id) && rows.set(id, row));
      const titles = new Set();
      this.there = there.map(({ of, lost, title, ...more }) => {
        let name = title;
        for (let k = 2; titles.has(plain(name)); k++) name = `${title} (${k})`;
        titles.add(plain(name));
        return { ...more, title: name, items: of.map((id) => (id < 0 ? entry(lost[-1 - id]) : rows.get(id))) };
      });
      const marks = (kept ?? []).flatMap(({ items }) => items.filter((one) => typeof one === "string"));
      const found = new Map(store.findAll(marks).map((row, k) => [marks[k], row]));
      this.own = (kept ?? []).map(({ items, ...more }) => ({ ...more, own: true, items: items.map((one) => found.get(one) ?? (typeof one === "string" ? { mark: one } : one)) }));
      // What was saved, and found in the vault since, needs no copy here any more.
      const before = this.own.length;
      this.own = this.own.filter((one) => {
        const same = this.there.find((other) => plain(other.title) === plain(one.title));
        return !same || said(same) !== said(one);
      });
      if (before !== this.own.length) this.written();
    }

    /** All of them by their titles; one that was changed here stands for that of the vault. */
    get all() {
      const here = new Set(this.own.map(({ title }) => plain(title)));
      const order = new Intl.Collator("en", { numeric: true, sensitivity: "base" });
      return [...this.own, ...this.there.filter(({ title }) => !here.has(plain(title)))].sort((a, b) => order.compare(a.title, b.title));
    }

    named(title) {
      return this.all.find((one) => plain(one.title) === plain(title));
    }

    /** That of the vault which one made here stands for. */
    beneath(list) {
      return list.own && this.there.find(({ title }) => plain(title) === plain(list.title));
    }

    /** The recordings, in its order. One that keeps itself up to date asks its query. */
    rows(list) {
      if (!list.query) return Uint32Array.from(list.items.filter((one) => typeof one === "number"));
      if (this.asking?.has(list)) return new Uint32Array(0); // (it asks for itself)
      this.asking = new Set([...(this.asking ?? []), list]);
      try {
        return qaudio.sort.sorted(this.store, this.search.find(qaudio.query.parse(list.query)), list.sort);
      } finally {
        this.asking.delete(list);
      }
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

    /** One that can be changed: itself, or a copy that stands for that of the vault. */
    mine(list) {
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

    /** Another title or note. That of the vault keeps its title: it is the name of its file. */
    describe(list, { title = list.title, note = list.note }) {
      const mine = this.mine(list);
      if (plain(title) !== plain(list.title)) mine.title = this.free(title), delete mine.file;
      else mine.title = title;
      mine.note = note;
      this.done();
      return mine;
    }

    /** Forget what was made here; that of the vault, if there is one, stands again. */
    drop(list) {
      this.own = this.own.filter((one) => one !== list);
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
