// The page: its parts put together, once the index has been read. What it shows is in its address: a
// click changes the address, and the page follows it, so that going back and forward work.
(function (root) {
  "use strict";
  const qfoto = root.qfoto;
  const { make } = qfoto;
  const DATA = ".qfoto/gallery/data";

  class Gallery {
    constructor(store, said, parts) {
      Object.assign(this, { store, said, ...parts });
      this.search = new qfoto.Search(store);
      this.trees = new qfoto.Trees(store);
      this.suggestions = new qfoto.Suggestions(this.search, this.trees);
      this.state = null;
      this.parts = [];
      this.places = new Map(); // a query -> how far its photos were scrolled
      this.box = new qfoto.Box(this.suggestions, (q, typing) => this.go({ q }, typing));
      this.panel = new qfoto.Panel(store, this.trees, {
        link: (query) => qfoto.place.write({ ...this.state, photo: "", q: qfoto.query.write(query) }),
        add: (part) => this.add(part),
      });
      this.grid = new qfoto.Grid(this.middle, store, said);
      this.nothing = make("div.nothing", { hidden: true }, make("p", {}, "No photos match."), make("button.button", { type: "button", onclick: () => this.go({ q: "" }) }, "Show all photos"));
      this.middle.append(this.nothing);
      this.searching.append(this.box.element);
      this.body.prepend(this.panel.element);
      this.controls();
      root.addEventListener("hashchange", () => this.follow());
      root.document.addEventListener("keydown", (event) => this.key(event));
      this.follow();
      this.search.prepare();
    }

    // --- what is shown ---

    /** Show something else. `instead`: in the place of what is shown now, as far as going back goes. */
    go(change, instead = false) {
      const address = qfoto.place.write({ ...this.state, ...change });
      if (address === qfoto.place.write(this.state)) return;
      if (instead) root.location.replace(address);
      else root.location.hash = address;
      this.follow(false);
    }

    /** Add a part to the query. */
    add(part) {
      const text = qfoto.query.writePart(part);
      if (this.parts.some((one) => qfoto.query.writePart(one) === text)) return;
      this.go({ q: qfoto.query.write([...this.parts, part]) });
    }

    /** Show what the address says. `back`: the address changed by itself, so return to the same place. */
    follow(back = true) {
      const state = qfoto.place.read(root.location.hash);
      const before = this.state;
      if (before && qfoto.place.write(before) === qfoto.place.write(state)) return;
      this.state = state;
      if (!before || before.q !== state.q || before.order !== state.order) this.find(before, back);
    }

    find(before, back) {
      const { q, order } = this.state;
      if (before) this.places.set(`${before.order} ${before.q}`, this.grid.y);
      try {
        this.parts = qfoto.query.parse(q);
      } catch (error) {
        if (before) return this.box.show(q); // it says what is wrong, and the photos stay as they were
        this.parts = [];
      }
      const found = this.search.find(this.parts);
      this.grid.show(order === "oldest" ? found.toReversed() : found);
      const place = back && this.places.get(`${order} ${q}`);
      if (place) this.grid.scrollTo(place);
      this.box.show(q);
      this.order.textContent = order === "oldest" ? "Oldest first" : "Newest first";
      this.nothing.hidden = found.length > 0 || !this.store.count;
      this.count.textContent = found.length === 1 ? "1 photo" : `${qfoto.number(found.length)} photos`;
      root.document.title = q ? `${q} – ${this.said.title}` : this.said.title;
      // The photos first. Once they have been drawn, the panel's counts.
      const { parts } = this;
      const count = () => parts === this.parts && this.panel.show(found, parts);
      if (before) requestAnimationFrame(() => setTimeout(count));
      else if (root.requestIdleCallback) root.requestIdleCallback(count, { timeout: 1500 });
      else setTimeout(count, 200);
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
      order.addEventListener("click", () => this.go({ order: this.state.order === "oldest" ? "newest" : "oldest" }));
      this.hiding(this.left, this.panel.element, "left", root.innerWidth > 900);
    }

    /** A button that hides a panel; the gallery remembers. */
    hiding(button, panel, name, usually) {
      const set = (shown) => {
        panel.hidden = !shown;
        button.setAttribute("aria-pressed", String(shown));
      };
      set(qfoto.remember(name) ?? usually);
      button.addEventListener("click", () => {
        set(panel.hidden);
        qfoto.remember(name, !panel.hidden);
      });
    }

    key(event) {
      if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey) return;
      if (event.target.closest("input, textarea, select")) return;
      if (event.key === "/") {
        event.preventDefault();
        this.box.input.focus();
      }
    }
  }

  async function begin() {
    const said = qfoto.said();
    if (!said) return sorry("The gallery's data could not be read.");
    const store = new qfoto.Store(said.photos);
    const button = (name, label, text) => make(`button.button.${name}`, { type: "button", "aria-label": label, title: label }, text);
    const parts = {
      left: button("side", "The panel on the left", make("span.icon.left-side")),
      searching: make("div.searching"),
      count: make("span.count", { role: "status" }, "Reading…"),
      order: make("button.button", { type: "button", title: "Which photos come first" }, "Newest first"),
      size: make("input", { type: "range", min: "80", max: "480", step: "10", "aria-label": "Size of the photos" }),
      middle: make("main.middle"),
    };
    parts.body = make("div.body", {}, parts.middle);
    document.body.append(
      make("div.page", {},
        make("header.bar", {}, parts.left, make("h1.title", {}, said.title), parts.searching, parts.count, parts.order, make("label.size", {}, make("span", {}, "Size"), parts.size)),
        parts.body),
    );
    try {
      // The pieces are asked for at the same time and joined in their own order.
      const pieces = said.pieces.map(([number, mark]) => qfoto.load(`${DATA}/photos-${number}.js?${mark}`, `piece ${number}`));
      for (const piece of pieces) store.add(await piece);
    } catch (error) {
      return sorry(`${error.message}. The gallery can be made again with: qfoto scan`);
    }
    qfoto.gallery = new Gallery(store.finish(), said, parts);
    root.dispatchEvent(new Event("qfoto ready"));
  }

  function sorry(message) {
    document.body.append(make("div.nothing", { role: "alert" }, message));
  }

  begin();
})(window);
