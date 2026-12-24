// The left panel: ways to narrow down. Each entry is a link that writes the query. Beside it is how
// many of the photos shown it has, and after a `/` how many the library has, where that is more.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const { make } = qfoto;
  const FEW = 10; // entries of a section, until all are asked for

  const SECTIONS = [
    ["date", "Dates"],
    ["person", "People"],
    ["tag", "Tags"],
    ["place", "Places"],
    ["camera", "Cameras"],
    ["kind", "Photos and videos"],
  ];

  class Panel {
    /** `link(parts)` gives the address of a query; `add(...parts)` adds to the one there is. */
    constructor(store, trees, { link, add }) {
      Object.assign(this, { store, trees, link, add });
      this.folded = new Set(qfoto.remember("folded") || []);
      this.open = new Set(); // entries whose children are shown
      this.whole = new Set(); // sections with all their entries shown
      this.counts = new Map(); // of the whole library
      this.before = []; // more sections, shown first: what they draw is given by a function
      this.element = make("nav.left", { "aria-label": "Narrow down" });
      this.element.addEventListener("click", (event) => this.clicked(event));
    }

    /** Show the counts for these photos, found by these parts of a query. */
    show(rows, parts) {
      Object.assign(this, { rows, parts });
      const shown = (part) => (part.field === "person" ? { ...part, values: part.values.map((name) => this.store.persons.name(name)) } : part);
      this.written = new Set(parts.map((part) => qfoto.query.writePart(shown(part))));
      this.draw();
    }

    draw() {
      const scrolled = this.element.scrollTop;
      const focused = root.document.activeElement?.closest?.(".left [data-key]")?.dataset.key;
      const all = make("a.entry.all", { href: this.link([]), "data-key": "all", "aria-current": this.parts.length ? null : "true" },
        make("span.name", {}, "All photos"), make("span.n", {}, qfoto.number(this.store.count)));
      this.element.replaceChildren(all, ...this.before.flatMap((draw) => draw(this)).filter(Boolean), ...SECTIONS.map(([field, title]) => this.section(field, title)).filter(Boolean));
      this.element.scrollTop = scrolled;
      if (focused) this.element.querySelector(`[data-key="${CSS.escape(focused)}"]`)?.focus({ preventScroll: true });
    }

    section(field, title) {
      const tops = this.entries(field);
      if (!tops.length) return null;
      return this.fold(field, title, () => {
        const all = this.whole.has(field) || tops.length <= FEW + 2;
        return [
          make("ul", {}, (all ? this.inOrder(field, tops) : this.first(field, tops)).map((one) => this.entry(one))),
          tops.length > FEW + 2 &&
            make("button.show", { type: "button", "data-whole": field, "data-key": `whole ${field}` }, all ? "Show fewer" : `Show all ${qfoto.number(tops.length)}`),
        ];
      });
    }

    /** A section with its title, which folds it. What is in it is only worked out while it is open.
     * `beside` is shown at the end of the title. */
    fold(name, title, inside, beside = null) {
      const folded = this.folded.has(name);
      return make("section", { "aria-label": title },
        make("h2", {}, make("button", { type: "button", "data-fold": name, "data-key": `fold ${name}`, "aria-expanded": String(!folded) }, title), beside),
        ...(folded ? [] : inside().filter(Boolean)));
    }

    // --- entries: { key, name, part, n, all, below, order } ---

    /** The first entries of a long section: those with most of the photos shown, or the newest years. */
    first(field, tops) {
      if (field === "date") {
        const with_ = tops.filter((one) => one.n || this.chosen(one));
        return (with_.length ? with_ : tops).slice(0, FEW);
      }
      return tops.toSorted((a, b) => b.n - a.n || b.all - a.all).slice(0, FEW);
    }

    inOrder(field, entries) {
      return field === "date" || field === "kind" ? entries : entries.toSorted((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
    }

    chosen(entry) {
      return this.written.has(qfoto.query.writePart(entry.part));
    }

    /** How many photos each value has: of those shown, and of the whole library. */
    counted(field, count) {
      if (!this.counts.has(field)) this.counts.set(field, count(this.store.byDate));
      const all = this.counts.get(field);
      return [this.rows.length === this.store.count ? all : count(this.rows), all];
    }

    entries(field) {
      const { pair } = qfoto.query;
      if (field === "kind") {
        const [n, all] = this.counted(field, (rows) => {
          let videos = 0;
          for (const row of rows) videos += this.store.video[row];
          return [rows.length - videos, videos];
        });
        if (!all[0] || !all[1]) return [];
        return ["photo", "video"].map((kind, k) => ({ key: `kind ${kind}`, name: k ? "Videos" : "Photos", part: pair(field, kind), n: n[k], all: all[k], below: [] }));
      }
      if (field === "date") return this.dates();
      const tree = this.trees.get(field);
      const [n, all] = this.counted(field, (rows) => this.trees.count(field, rows));
      const entry = (at) => {
        const node = tree.nodes[at];
        return {
          key: `${field} ${at}`, name: node.name, n: n[at], all: all[at],
          page: field === "person" ? this.store.persons.of(node.name)?.link : null,
          get part() {
            return pair(field, tree.value(at));
          },
          get below() {
            return node.below.map(entry);
          },
          has: node.below.length > 0,
        };
      };
      return tree.top.map(entry);
    }

    dates() {
      const { pair } = qfoto.query;
      const { date } = this.store;
      const [n, all] = this.counted("date", (rows) => {
        const counts = new Map(); // 2019 and 201907
        for (let k = 0; k < rows.length; k++) {
          const month = Math.floor(date[rows[k]] / 1e8);
          const year = Math.floor(month / 100);
          counts.set(year, (counts.get(year) || 0) + 1);
          if (month % 100) counts.set(month, (counts.get(month) || 0) + 1);
        }
        return counts;
      });
      const entry = (at, name, value) => ({ key: `date ${at}`, name, part: pair("date", value), n: n.get(at) || 0, all: all.get(at), below: [] });
      const years = [...all.keys()].filter((at) => at > 0 && at < 10000).sort((a, b) => b - a).map((year) => {
        const months = [];
        for (let month = 1; month <= 12; month++) {
          const at = year * 100 + month;
          if (all.has(at)) months.push(entry(at, qfoto.MONTHS[month - 1], `${year}-${String(month).padStart(2, "0")}`));
        }
        return { ...entry(year, String(year), String(year).padStart(4, "0")), below: months, has: months.length > 0 };
      });
      if (all.has(0)) years.push({ ...entry(0, "Undated", ""), part: pair("missing", "date") });
      return years;
    }

    entry(one) {
      const { key, name, part, n, all } = one;
      const open = this.open.has(key);
      const more = one.has && make("button.more", { type: "button", "data-open": key, "data-key": `open ${key}`, "aria-expanded": String(open), "aria-label": `What is in ${name}` });
      const link = make("a.entry", {
        href: this.link([part]), "data-key": key, "aria-current": this.chosen(one) ? "true" : null, class: n ? "entry" : "entry none",
        title: `${name}: ${n === all ? "" : `${qfoto.number(n)} of the photos shown, `}${qfoto.number(all)} in the library`,
      }, make("span.name", {}, name), make("span.n", {}, qfoto.number(n), n === all ? null : make("small", {}, `/${qfoto.number(all)}`)));
      link.narrows = part; // (`part` is the browser's own)
      return make("li", {}, more || null, link, qfoto.pageOf(name, one.page, `page ${key}`), open && one.has ? make("ul", {}, this.inOrder(key.split(" ")[0], one.below).map((below) => this.entry(below))) : null);
    }

    // --- clicks ---

    clicked(event) {
      const button = event.target.closest("button");
      const { fold, open, whole } = button?.dataset || {};
      const turn = (set, name) => (set.has(name) ? set.delete(name) : set.add(name));
      if (fold) turn(this.folded, fold), qfoto.remember("folded", [...this.folded]);
      else if (open) turn(this.open, open);
      else if (whole) turn(this.whole, whole);
      else {
        const link = event.target.closest("a");
        if (!link?.narrows || !(event.metaKey || event.ctrlKey)) return; // a plain click follows the link
        event.preventDefault();
        return this.add(...[link.narrows].flat());
      }
      this.draw();
    }
  }

  qfoto.Panel = Panel;
})(window);
