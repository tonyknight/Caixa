// The page: its parts put together, once the index has been read. What it shows is in its address: a
// click changes the address, and the page follows it, so that going back and forward work.
(function (root) {
  "use strict";
  const qfoto = root.qfoto;
  const { make } = qfoto;
  const DATA = ".qfoto/gallery/data";
  const narrow = () => root.matchMedia("(max-width: 900px)").matches;

  class Gallery {
    constructor(store, said, albums, parts) {
      Object.assign(this, { store, said, ...parts });
      this.search = new qfoto.Search(store);
      this.trees = new qfoto.Trees(store);
      this.suggestions = new qfoto.Suggestions(this.search, this.trees);
      this.state = null;
      this.parts = [];
      this.places = new Map(); // a query -> how far its photos were scrolled
      const link = (query) => qfoto.place.write({ ...this.state, photo: "", q: qfoto.query.write(query) });
      const add = (...parts) => this.add(...parts);
      this.changes = qfoto.changes ? new qfoto.Changes(this) : null;
      this.box = new qfoto.Box(this.suggestions, (q, typing) => this.go({ q }, typing), this.changes && (() => this.changes.save()));
      this.panel = new qfoto.Panel(store, this.trees, { link, add });
      this.albums = new qfoto.Albums(store, this.search, link, this.changes);
      this.suggestions.albums = this.albums;
      this.panel.before.push((panel) => this.albums.draw(panel));
      this.full = new qfoto.Full(store, said);
      this.info = new qfoto.Info(store, this.trees, this.full, { link, add, albums: (row) => this.albums.of(row), put: this.changes && ((row) => this.changes.put([row])) });
      this.grid = new qfoto.Grid(this.middle, store, said, { open: (row) => this.open(row), choose: (row) => this.info.show(row), pick: this.changes && (() => this.selected()) });
      this.detail = new qfoto.Detail(store, { to: (row) => this.open(row), close: () => this.close(), faces: async (row) => (await this.full.of(row))?.faces ?? [], clip: async (row) => (await this.full.of(row))?.clip });
      const world = new qfoto.World(".qfoto/gallery/app/world", said.streets && ".qfoto/map-cache");
      this.map = new qfoto.MapView(store, world, { photos: (part) => this.here(part) });
      this.info.small = new qfoto.SmallMap(world, (at) => this.onMap(at));
      this.nothing = make("div.nothing", { hidden: true }, make("p", {}, "No photos match."), make("button.button", { type: "button", onclick: () => this.go({ q: "" }) }, "Show all photos"));
      this.several = make("div.foot.several", { hidden: true });
      this.middle.append(this.map.element, this.nothing, this.several);
      this.searching.append(this.box.element);
      this.body.prepend(this.panel.element);
      this.body.append(this.info.element);
      root.document.body.append(this.detail.element);
      this.controls();
      this.setAlbums(albums, JSON.stringify([said.pieces, said.albums]));
      root.addEventListener("hashchange", () => this.follow());
      root.document.addEventListener("keydown", (event) => this.key(event));
      this.show(qfoto.place.read(root.location.hash), true);
      this.search.prepare();
    }

    setAlbums(list, mark) {
      this.albums.set(list, mark);
      delete this.suggestions.counts.album;
    }

    // --- what is shown ---

    /** Show something else. `instead`: in the place of what is shown now, as far as going back goes.
     * `keep` as for `find`. */
    go(change, instead = false, keep = false) {
      const state = { ...this.state, ...change };
      const address = qfoto.place.write(state);
      if (address === qfoto.place.write(this.state)) return;
      // Browsers do not like an address that changes with every key: it is written when they rest.
      clearTimeout(this.writing);
      if (instead) this.writing = setTimeout(() => this.write(), 120);
      else {
        this.write();
        root.location.hash = address;
      }
      this.show(state, false, keep);
    }

    /** Write in the address what is shown. */
    write() {
      clearTimeout(this.writing);
      this.writing = 0;
      const address = qfoto.place.write(this.state);
      if (address !== qfoto.place.write(qfoto.place.read(root.location.hash))) root.location.replace(address);
    }

    /** The address changed: by going back or forward, a link, or by hand. */
    follow() {
      if (this.writing) return this.write();
      const state = qfoto.place.read(root.location.hash);
      if (qfoto.place.write(state) !== qfoto.place.write(this.state)) this.show(state, true);
    }

    /** `back`: return to where these photos were scrolled to. */
    show(state, back = false, keep = false) {
      const before = this.state;
      this.state = state;
      if (!before || before.q !== state.q || before.order !== state.order) this.find(before, back, keep);
      if (!before || before.view !== state.view || state.view === "map") this.view(before?.view);
      if ((before?.photo ?? "") !== state.photo) this.look(state.photo, !before);
      this.name();
    }

    /** Add parts to the query; those it has already are not added. */
    add(...parts) {
      const there = new Set(this.parts.map(qfoto.query.writePart));
      this.go({ photo: "", q: qfoto.query.write([...this.parts, ...parts.filter((part) => !there.has(qfoto.query.writePart(part)))]) });
    }

    /** `keep`: the photos may be others although the query is the same, and those on the screen stay. */
    find(before, back, keep = false) {
      const { q, order } = this.state;
      if (before) this.places.set(`${before.order} ${before.q}`, this.grid.y);
      try {
        this.parts = qfoto.query.parse(q);
      } catch (error) {
        if (before) return this.box.show(q); // it says what is wrong, and the photos stay as they were
        this.parts = [];
      }
      const found = this.search.find(this.parts);
      this.grid.show(order === "oldest" ? found.toReversed() : found, keep);
      const place = back && this.places.get(`${order} ${q}`);
      if (place) this.grid.scrollTo(place);
      this.box.show(q);
      this.order.textContent = order === "oldest" ? "Oldest first" : "Newest first";
      this.nothing.hidden = found.length > 0 || !this.store.count;
      this.count.textContent = found.length === 1 ? "1 photo" : `${qfoto.number(found.length)} photos`;
      if (this.grid.chosen < 0) this.info.show(-1);
      // The photos first. Once they have been drawn, the panel's counts.
      const { parts } = this;
      const count = () => parts === this.parts && this.panel.show(found, parts);
      if (before) requestAnimationFrame(() => setTimeout(count));
      else if (root.requestIdleCallback) root.requestIdleCallback(count, { timeout: 1500 });
      else setTimeout(count, 200);
    }

    // --- after a change of the albums ---

    /** The server's answer: all the albums there are now. A query that named one which has another name
     * or place now goes on naming it; one that is gone is left out. */
    changed({ albums, mark }) {
      const before = this.albums.parts();
      this.setAlbums(albums, JSON.stringify([this.said.pieces, mark]));
      const now = this.albums.parts();
      const texts = new Map([...before].map(([key, text]) => [text, now.get(key)]));
      const was = this.parts.map(qfoto.query.writePart);
      const is = was.map((text) => (texts.has(text) ? texts.get(text) : text));
      if (is.some((text, k) => text !== was[k])) this.go({ q: is.filter(Boolean).join(" ") }, true, true);
      else this.find(this.state, false, true);
      this.info.show();
    }

    /** Say something for a while, with a link to an album when one is given. */
    say(text, album) {
      const [one] = album === undefined ? [] : this.albums.albums().filter(({ id }) => id === album);
      const link = one && make("a", { href: qfoto.place.write({ ...this.state, view: "photos", photo: "", q: qfoto.query.write([this.albums.part(one.path)]) }) }, "Show it");
      this.told?.remove();
      this.told = make("p.note.told", { role: "status" }, text, link ? " · " : null, link);
      (this.detail.shown ? this.detail.body.firstChild : this.middle).append(this.told);
      clearTimeout(this.telling);
      this.telling = setTimeout(() => this.told.remove(), 6000);
    }

    // --- several photos ---

    /** Say how many are selected, and what can be done with them. */
    selected() {
      const n = this.grid.picked.size;
      this.several.hidden = !n || this.state.view === "map";
      if (!n) return;
      const button = (text, onclick) => make("button.button", { type: "button", onclick }, text);
      const album = this.albums.named(this.parts);
      this.several.replaceChildren(
        make("p", { role: "status" }, n === 1 ? "1 photo selected" : `${qfoto.number(n)} photos selected`),
        button("Add to an album…", () => this.changes.put(this.grid.picked)),
        ...(album ? [button(`Take out of “${album.name}”`, () => this.changes.take(album, this.grid.picked))] : []),
        make("button.button", { type: "button", title: "Select none (Escape)", onclick: () => (this.grid.select([]), this.grid.focus()) }, "Clear"),
      );
    }

    // --- the map ---

    /** The photos, or the map in their place. */
    view(before) {
      const { map, grid, state } = this;
      const is = state.view === "map";
      if (is) map.show(grid.rows, state.q);
      else map.hide();
      if (before === state.view) return;
      this.mapping.setAttribute("aria-pressed", String(is));
      grid.scroller.inert = is;
      this.order.hidden = this.size.parentNode.hidden = is;
      this.selected();
      if (is && !this.detail.shown) map.element.focus({ preventScroll: true });
      // The links of the panels keep what is shown now: the photos, or the map.
      if (this.panel.parts) this.panel.draw();
      if (this.info.row >= 0) this.info.show();
    }

    /** Show the photos of an area of the map, or those with no position. */
    here(part) {
      const parts = this.parts.filter((one) => one.field !== part.field);
      this.go({ view: "photos", photo: "", q: qfoto.query.write([...parts, { not: false, exact: part.values.map(() => false), ...part, values: part.values.map(String) }]) });
    }

    /** Where a photo was taken, on the map. */
    onMap(at) {
      this.map.kept.set(this.state.q, at);
      this.map.query = undefined;
      this.go({ view: "map", photo: "" });
    }

    name() {
      const { q, photo } = this.state;
      const row = this.detail.row;
      root.document.title = photo && row >= 0 ? `${this.store.name(row)} – ${this.said.title}` : q ? `${q} – ${this.said.title}` : this.said.title;
    }

    // --- one photo ---

    /** Open a photo; from one to the next, going back still leads to the gallery. */
    open(row) {
      this.row = row;
      const already = this.detail.shown;
      if (!already) this.entered = true; // so that going back is the way out
      this.go({ photo: this.store.mark(row) }, already);
      if (this.detail.row !== row) this.look(this.state.photo); // (two photos can have one fingerprint)
    }

    /** Back to the gallery, to the same place. */
    close() {
      if (!this.entered) return this.go({ photo: "" }, true);
      this.write();
      root.history.back();
    }

    /** Show the photo with this fingerprint, or the gallery when there is none. */
    look(mark, first = false) {
      const { detail, grid, info } = this;
      let row = this.row;
      this.row = -1;
      if (mark && (row === undefined || row < 0 || this.store.mark(row) !== mark)) row = this.store.find(mark);
      this.missing(Boolean(mark) && row < 0);
      if (mark && row >= 0) {
        detail.show(grid.rows, row);
        detail.body.append(info.element);
        root.document.querySelector(".page").inert = true;
      } else if (detail.shown || first) {
        detail.hide();
        this.entered = false;
        root.document.querySelector(".page").inert = false;
        this.body.append(info.element);
        if (!first) grid.focus();
        return;
      }
      if (row < 0) return;
      grid.set(row);
      info.show(row);
    }

    /** A link to a photo that is not here. */
    missing(is) {
      this.lost?.remove();
      if (!is) return;
      const gone = () => this.go({ photo: "" }, true);
      this.lost = make("div.lost", { role: "alert" }, make("p", {}, "The photo this link leads to is not in this library, or is missing from it."), make("button.button", { type: "button", onclick: gone }, "Show the gallery"));
      this.middle.append(this.lost);
    }

    // --- the controls above ---

    controls() {
      const { size, order, grid } = this;
      size.value = qfoto.remember("size") || 200;
      grid.height = Number(size.value);
      size.addEventListener("input", () => {
        grid.size(Number(size.value));
        qfoto.remember("size", grid.height);
      });
      this.mapping.addEventListener("click", () => this.go({ view: this.state.view === "map" ? "photos" : "map" }));
      order.addEventListener("click", () => this.go({ order: this.state.order === "oldest" ? "newest" : "oldest" }));
      this.uncover = []; // each hides a panel that lies over the photos, and says whether it did
      this.hiding([this.left], this.panel.element, "left", true);
      this.about = this.hiding([this.right, this.detail.about], this.info.element, "right", root.innerWidth > 1200, () => this.info.stale && this.info.show());
    }

    /** Buttons that hide a panel; the gallery remembers. What comes back does the same as a click.
     * In a narrow window (as in gallery.css) a panel lies over the photos: it is hidden at first, and
     * again with Escape or once something in it is chosen. */
    hiding(buttons, panel, name, usually, then = () => {}) {
      const set = (shown) => {
        panel.hidden = !shown;
        for (const button of buttons) button.setAttribute("aria-pressed", String(shown));
        then();
      };
      const turn = () => {
        set(panel.hidden);
        if (!narrow()) qfoto.remember(name, !panel.hidden);
      };
      set(!narrow() && (qfoto.remember(name) ?? usually));
      for (const button of buttons) button.addEventListener("click", turn);
      panel.addEventListener("click", (event) => {
        if (narrow() && !event.defaultPrevented && event.target.closest("a")) set(false);
      });
      this.uncover.push(() => {
        const over = narrow() && !panel.hidden;
        if (over) set(false);
        return over;
      });
      return turn;
    }

    key(event) {
      if (event.defaultPrevented || event.altKey) return;
      if (event.target.closest("input, textarea, select, dialog")) return;
      if (event.metaKey || event.ctrlKey) {
        const all = qfoto.changes && event.key.toLowerCase() === "a" && !this.detail.shown && this.state.view !== "map";
        if (all) event.preventDefault(), this.grid.select(this.grid.rows);
        return;
      }
      if (this.keys(event)) event.preventDefault();
    }

    /** Whether the key meant something. */
    keys(event) {
      if (event.key === "i" || event.key === "I") return this.about(), true;
      if (event.key === "Escape" && this.uncover.map((hide) => hide()).some(Boolean)) return true;
      if (this.detail.shown) return this.detail.key(event);
      if (event.key === "/") return this.box.input.focus(), true;
      if (event.target.closest(".left, .right, .bar") && event.key !== "Escape") return false;
      if (this.state.view === "map") return event.key === "Escape" ? (this.go({ view: "photos" }), true) : this.map.key(event);
      return this.grid.key(event);
    }
  }

  async function begin() {
    const said = qfoto.said();
    if (!said) return sorry("The gallery's data could not be read.");
    const store = new qfoto.Store(said.photos);
    const button = (name, label, text) => make(`button.button.${name}`, { type: "button", "aria-label": label, title: label }, text);
    const parts = {
      left: button("side", "The panel on the left", make("span.icon.left-side")),
      right: button("side", "About the photo", make("span.icon.right-side")),
      searching: make("div.searching"),
      count: make("span.count", { role: "status" }, "Reading…"),
      mapping: make("button.button", { type: "button", title: "Where these photos were taken" }, "Map"),
      order: make("button.button", { type: "button", title: "Which photos come first" }, "Newest first"),
      size: make("input", { type: "range", min: "80", max: "480", step: "10", "aria-label": "Size of the photos" }),
      middle: make("main.middle"),
    };
    parts.body = make("div.body", {}, parts.middle);
    document.body.append(
      make("div.page", {},
        make("header.bar", {}, parts.left, make("h1.title", {}, said.title), parts.searching, parts.count, parts.mapping, parts.order, make("label.size", {}, make("span", {}, "Size"), parts.size), parts.right),
        parts.body),
    );
    let albums = [];
    let people = null;
    try {
      // The pieces are asked for at the same time and joined in their own order.
      const pieces = said.pieces.map(([number, mark]) => qfoto.load(`${DATA}/photos-${number}.js?${mark}`, `piece ${number}`));
      if (said.albums) albums = qfoto.load(`${DATA}/albums.js?${said.albums}`, "albums");
      if (said.people) people = qfoto.load(`${DATA}/people.js?${said.people}`, "people");
      for (const piece of pieces) store.add(await piece);
      [albums, people] = await Promise.all([albums, people]);
    } catch (error) {
      return sorry(`${error.message}. The gallery can be made again with: qfoto scan`);
    }
    store.persons = new qfoto.People(people);
    const { back } = store.persons;
    if (qfoto.reach(back?.link)) parts.left.after(make("a.button.back", { href: back.link, title: `Back to ${back.name}`, rel: "noreferrer" }, back.name));
    qfoto.gallery = new Gallery(store.finish(), said, albums, parts);
    root.dispatchEvent(new Event("qfoto ready"));
  }

  function sorry(message) {
    document.body.append(make("div.nothing", { role: "alert" }, message));
  }

  begin();
})(window);
