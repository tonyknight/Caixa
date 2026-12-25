// Smart albums and albums: two sections at the top of the left panel. A smart album finds its photos
// by its query; how many it has is worked out while nothing else is going on, a little at a time, and
// remembered until the library changes.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const { make } = qfoto;
  const later = root.requestIdleCallback?.bind(root) || ((work) => setTimeout(() => work({ timeRemaining: () => 8 }), 30));

  class Albums {
    /** `link(parts)` as for the panel. `changes`, where albums can be changed, does that. */
    constructor(store, search, link, changes = null) {
      Object.assign(this, { store, search, link, changes });
      this.waiting = new Map(); // a query -> where in the panel its count is to be shown
      this.counts = new Map(); // a query -> how many photos it finds
      this.open = new Set(qfoto.remember("open albums") || []); // folders
      this.list = [];
      this.rows = new Map(); // an album's id -> its rows
    }

    /** What there is. `mark` changes with the library: counts remembered with another are not used. */
    set(list, mark) {
      Object.assign(this, { list, mark });
      const { id, count } = this.store;
      const row = new Map();
      for (const { photos } of this.albums()) for (const photo of photos) row.set(photo, -1);
      if (row.size) for (let k = 0; k < count; k++) if (row.has(id[k])) row.set(id[k], k);
      this.rows = new Map();
      this.search.albums = this.albums().map((album) => {
        const rows = Uint32Array.from(album.photos.map((photo) => row.get(photo)).filter((k) => k >= 0));
        this.rows.set(album.id, rows);
        return { levels: album.path, rows };
      });
      this.search.forget("album");
      this.tree = new qfoto.Tree("album", { list: this.albums().map(({ path }) => path) }, (path) => path);
      const kept = qfoto.remember("counts");
      this.counts = new Map(kept?.mark === mark ? kept.counts : []);
      this.count();
    }

    /** All of one kind, each with its `path`: its folders, and its name. */
    *each(kind, list = this.list, above = []) {
      for (const one of list) {
        const path = [...above, one.name];
        if (one.kind === kind) yield { ...one, path };
        if (one.holds) yield* this.each(kind, one.holds, path);
      }
    }
    albums() {
      return [...this.each("album")];
    }

    /** The query that finds an album's photos, and no others. */
    part(path) {
      return qfoto.query.pair("album", this.tree.value(this.tree.find(path)));
    }

    /** How a query names each album, and each folder with albums in it: "album 3" -> its text. */
    parts() {
      const texts = new Map();
      for (const kind of ["album", "folder"]) {
        for (const { id, path } of this.each(kind)) if (this.tree.find(path) !== undefined) texts.set(`${kind} ${id}`, qfoto.query.writePart(this.part(path)));
      }
      return texts;
    }

    /** The one album these parts of a query name; undefined when it is none, or several. */
    named(parts) {
      const texts = new Set(parts.map(qfoto.query.writePart));
      const found = this.albums().filter(({ path }) => texts.has(qfoto.query.writePart(this.part(path))));
      return found.length === 1 ? found[0] : undefined;
    }

    /** The albums a photo is in. */
    of(row) {
      return this.albums().filter(({ id }) => this.rows.get(id).includes(row)).map(({ name, path }) => ({ name, part: this.part(path) }));
    }

    // --- how many photos a smart album has ---

    /** Work out the counts not known yet, one step whenever there is time. */
    count() {
      const run = (this.running = {});
      const queries = [...new Set([...this.each("smart")].map(({ query }) => query))].filter((query) => !this.counts.has(query));
      let steps = null;
      const next = (time) => {
        if (run !== this.running) return; // the albums changed meanwhile
        do {
          if (!steps) {
            if (!queries.length) return this.remember();
            steps = this.steps(queries[0]);
          }
          const { done, value } = steps.next();
          if (!done) continue;
          const query = queries.shift();
          this.counts.set(query, value);
          for (const show of this.waiting.get(query) || []) show(value);
          steps = null;
        } while (time.timeRemaining() > 12);
        later(next);
      };
      later(next);
    }

    *steps(query) {
      const parts = this.read(query);
      return parts && (yield* this.search.counting(parts));
    }

    remember() {
      const { mark } = this;
      if (this.counts.size) qfoto.remember("counts", { mark, counts: [...this.counts] });
    }

    // --- in the panel ---

    /** The two sections; `panel` is the left panel they are in. */
    draw(panel) {
      this.waiting.clear();
      return [["smart", "Smart albums"], ["album", "Albums"]].map(([kind, title]) => {
        const list = this.only(kind, this.list);
        if (!list.length && !this.changes) return null;
        const inside = () => (list.length ? [make("ul", {}, list.map((one) => this.entry(one, kind, panel, [])))] : [make("p.empty", {}, kind === "smart" ? "Search for something, then save it here." : "None yet.")]);
        const anew = this.changes && kind === "album" && make("button.new", { type: "button", "data-key": "new album", "aria-label": "New album or folder", title: "New album or folder", onclick: () => this.changes.make() }, "+");
        return panel.fold(kind, title, inside, anew || null);
      });
    }

    /** The button beside an entry that changes it. */
    edit(one, kind, key) {
      if (!this.changes) return null;
      const label = `Change ${one.name}`;
      return make("button.beside", { type: "button", "data-key": `change ${key}`, "aria-label": label, title: label, onclick: () => this.changes.change(one, kind) }, "…");
    }

    /** One kind, in its folders. A folder with nothing in it is among the albums. */
    only(kind, list) {
      return list.flatMap((one) => {
        if (one.kind !== "folder") return one.kind === kind ? [one] : [];
        const holds = this.only(kind, one.holds);
        return holds.length || (kind === "album" && !one.holds.length) ? [{ ...one, holds }] : [];
      });
    }

    entry(one, kind, panel, above) {
      const path = [...above, one.name];
      const key = `${kind} ${one.kind} ${one.id}`;
      if (one.kind === "folder") {
        const open = this.open.has(key);
        const turn = () => {
          open ? this.open.delete(key) : this.open.add(key);
          qfoto.remember("open albums", [...this.open]);
          panel.draw();
        };
        return make("li", {},
          make("button.entry.folder", { type: "button", "aria-expanded": String(open), "data-key": key, title: one.about, onclick: turn }, make("span.name", {}, one.name)), this.edit(one, kind, key),
          open ? make("ul", {}, one.holds.map((inside) => this.entry(inside, kind, panel, path))) : null);
      }
      const parts = kind === "smart" ? this.read(one.query) : [this.part(path)];
      const chosen = parts && qfoto.query.write(parts) === qfoto.query.write(panel.parts);
      const count = make("span.n");
      const link = make("a", { class: parts ? "entry" : "entry none", href: parts && this.link(parts), "data-key": key, "aria-current": chosen ? "true" : null }, make("span.name", {}, one.name), count);
      const show = (n) => {
        count.textContent = n === undefined ? "" : n === null ? "?" : qfoto.number(n);
        const many = n >= 0 && n !== null && (n === 1 ? "1 photo" : `${qfoto.number(n)} photos`);
        link.title = [one.about, parts ? one.query : `This query cannot be read: ${one.query}`, many].filter(Boolean).join("\n");
      };
      if (kind === "smart") {
        show(parts && this.counts.get(one.query));
        this.waiting.set(one.query, [...(this.waiting.get(one.query) || []), show]);
      } else show(this.rows.get(one.id).length);
      link.narrows = parts;
      return make("li", {}, link, this.edit(one, kind, key));
    }

    /** The parts of a smart album's query; null when it cannot be read. */
    read(query) {
      try {
        return qfoto.query.parse(query);
      } catch (error) {
        return null;
      }
    }
  }

  qfoto.Albums = Albums;
})(typeof window === "undefined" ? globalThis : window);
