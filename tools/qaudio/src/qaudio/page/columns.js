// Three columns side by side above the songs: genre, artist, album. What is chosen in one narrows the
// next ones. It is all in the query: choosing changes it, and a query from elsewhere shows here.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;
  const HIGH = 30;
  const FIELDS = { artist: ["genre", "artist", "album"], show: ["station", "show", "year"] };
  const SEVERAL = { genre: ["genre", "genres"], artist: ["artist", "artists"], album: ["album", "albums"], station: ["station", "stations"], show: ["show", "shows"], year: ["year", "years"] };

  /** One column: everything there is, the first line, and each value beneath it. */
  class Column {
    /** `choose(values)` is called with what is chosen now; nothing for everything. */
    constructor(field, choose) {
      Object.assign(this, { field, choose, options: [], chosen: new Set(), at: 0 });
      this.id = `column-${field}`;
      const [, name] = SEVERAL[field];
      this.scroller = make("div.options", { role: "listbox", tabindex: "0", "aria-label": name[0].toUpperCase() + name.slice(1), "aria-multiselectable": "true", onkeydown: (event) => this.key(event), onclick: (event) => this.clicked(event) });
      this.scroller.addEventListener("scroll", () => (this.measure(), this.place()), { passive: true });
    }

    /** `from`: what these come from. As long as that is the same, one stays where one scrolled to. */
    show(options, from, values) {
      this.chosen = new Set(values.map(qaudio.key));
      if (from !== this.from) {
        this.from = from;
        this.options = options;
        this.keys = options.map(({ value }) => qaudio.key(value));
        this.rows = new qaudio.Rows(this.scroller, { count: options.length + 1, height: HIGH, draw: (line) => this.line(line), about: { role: "presentation" } });
        this.scroller.replaceChildren(this.rows.element);
        this.scroller.scrollTop = 0;
        this.fresh = true;
      } else this.rows.again();
      const first = this.keys.findIndex((key) => this.chosen.has(key));
      if (first < 0 || !this.chosen.has(this.keys[this.at - 1])) this.at = first + 1;
    }

    measure() {
      this.rows.measure();
    }

    place() {
      this.rows.place();
      if (this.fresh && this.scroller.clientHeight) {
        this.fresh = false;
        this.rows.reveal(this.at);
      }
    }

    line(line) {
      const option = this.options[line - 1];
      const chosen = option ? this.chosen.has(this.keys[line - 1]) : !this.chosen.size;
      const about = { role: "option", id: `${this.id}-${line}`, "aria-selected": String(chosen) };
      const inside = option ? [make("span.text", {}, option.value), make("span.n", {}, qaudio.number(option.count))] : make("span.text", {}, `All ${qaudio.count(this.options.length, SEVERAL[this.field])}`);
      return make(`div.option${line === this.at ? ".at" : ""}`, about, inside);
    }

    take(line, also) {
      this.mark(line);
      if (!line) return this.choose([]);
      const key = this.keys[line - 1];
      const chosen = also ? new Set(this.chosen) : new Set();
      if (!chosen.delete(key)) chosen.add(key);
      this.choose(this.options.filter((_, k) => chosen.has(this.keys[k])).map(({ value }) => value));
    }

    mark(line) {
      this.at = Math.max(0, Math.min(this.options.length, line));
      this.rows.reveal(this.at);
      for (const [other, element] of this.rows.drawn) element.classList.toggle("at", other === this.at);
      this.scroller.setAttribute("aria-activedescendant", `${this.id}-${this.at}`);
    }

    clicked(event) {
      const option = event.target.closest(".option");
      if (option) this.take(Number(option.id.split("-")[2]), event.ctrlKey || event.metaKey);
    }

    key(event) {
      const screen = Math.max(1, Math.floor(this.scroller.clientHeight / HIGH) - 1);
      const steps = { ArrowDown: 1, ArrowUp: -1, PageDown: screen, PageUp: -screen, Home: -Infinity, End: Infinity };
      if (event.key in steps) this.mark(this.at + steps[event.key]);
      else if (event.key === "Enter" || event.key === " ") this.take(this.at, event.ctrlKey || event.metaKey);
      else return;
      event.preventDefault();
      event.stopPropagation();
    }
  }

  class Columns {
    constructor(page, store) {
      Object.assign(this, { page, store });
      this.fields = FIELDS[store.said.centre];
      this.columns = this.fields.map((field, k) => new Column(field, (values) => this.choose(k, values)));
      this.element = make("div.columns", { role: "group", "aria-label": "Columns" }, this.columns.map(({ field, scroller }) => make("div.column", {}, make("span.above", { "aria-hidden": "true" }, SEVERAL[field][0]), scroller)));
      new ResizeObserver(() => this.columns.forEach((one) => one.rows && (one.measure(), one.place()))).observe(this.element);
    }

    /** Show what a query leaves in each. */
    show(state) {
      const { store, fields } = this;
      const parts = state.q ? qaudio.query.parse(state.q) : [];
      this.state = state;
      this.chosen = fields.map((field) => parts.find((part) => part.field === field && !part.not));
      this.others = parts.filter((part) => !this.chosen.includes(part));
      fields.forEach((field, k) => {
        const before = this.parts(k);
        const from = qaudio.query.write(before);
        const rows = () => store.search.find(before);
        this.columns[k].show(this.columns[k].from === from ? null : together(qaudio.among(store, rows(), field)), from, this.chosen[k]?.values ?? []);
      });
    }

    /** The query without what is chosen from the k-th column on. */
    parts(k) {
      return [...this.others, ...this.chosen.slice(0, k).filter(Boolean)];
    }

    choose(k, values) {
      const field = this.fields[k];
      const parts = this.parts(k);
      if (values.length) parts.push({ field, values, not: false, exact: values.map(() => false) });
      this.page.go(this.store, { ...this.state, q: qaudio.query.write(parts) });
    }

    measure() {
      for (const column of this.columns) column.measure();
    }

    place() {
      for (const column of this.columns) column.place();
    }
  }

  /** Albums of the same title are one line, as a query finds all of them. */
  function together(options) {
    const found = new Map();
    for (const { value, count } of options) {
      const key = qaudio.key(value);
      if (found.has(key)) found.get(key).count += count;
      else found.set(key, { value, count });
    }
    return [...found.values()];
  }

  qaudio.Columns = Columns;
})(typeof window === "undefined" ? globalThis : window);
