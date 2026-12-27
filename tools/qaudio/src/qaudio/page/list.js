// A list of recordings: any number, in columns. It is one stop for the Tab key; within it the arrows
// move, and Enter plays.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;
  const HIGH = 40;

  /** How wide a column is, what stands above it, and what is in it. `least`: the narrowest list it is in. `told`: it is
   * there when anything is known of it, and the most comes first. */
  const COLUMNS = {
    track: { title: "#", wide: "2.6rem", right: true, cell: (store, row) => store.track[row] || "" },
    place: { title: "#", wide: "2.6rem", right: true, cell: (store, row, page, line) => qaudio.number(line + 1) },
    title: { title: "Title", wide: "minmax(0, 5fr)" },
    artist: { title: "Artist", wide: "minmax(0, 3fr)", least: 620, cell: (store, row, page) => page.links(store, store.who(row, "artist")) },
    show: { title: "Show", wide: "minmax(0, 3fr)", least: 620, cell: (store, row, page) => page.links(store, store.who(row, "show")) },
    album: { title: "Album", wide: "minmax(0, 3fr)", least: 800, cell: (store, row, page) => store.album[row] >= 0 && page.albumLink(store, store.album[row]) },
    year: { title: "Year", wide: "3.4rem", right: true, least: 700, cell: (store, row, page) => store.date[row] >= 10000 && page.link(store, "year", String(Math.floor(store.date[row] / 10000))) },
    genre: { title: "Genre", wide: "minmax(0, 2fr)", least: 940, cell: (store, row, page) => page.commas(store.genres.list[store.genre[row]].map((genre) => page.link(store, "genre", genre))) },
    date: { title: "Date", wide: "9rem", least: 560, cell: (store, row) => qaudio.day(store.date[row]) },
    length: { title: "Length", wide: "4rem", right: true, cell: (store, row) => qaudio.time(store.length[row]) },
    plays: { title: "Plays", wide: "3.4rem", right: true, least: 520, told: true, cell: (store, row) => store.plays[row] > 0 && qaudio.number(store.plays[row]) },
    station: { title: "Station", wide: "6rem", least: 900, cell: (store, row, page) => page.commas(store.who(row, "station").map((name) => page.link(store, "station", store.names.name[name]))) },
    heard: { title: "Heard", wide: "6rem", least: 480, cell: (store, row) => store.speech?.left(row) || (store.heard[row] > 0 && make("span.given", { role: "img", "aria-label": "Heard" }, "✓")) },
    stars: { title: "Stars", wide: "5.2rem", least: 860, told: true, cell: (store, row) => (store.service ? rate(store.stars[row]) : stars(store.stars[row])) },
  };
  const GIVEN = new Set(["stars"]); // columns one can write in, with the service: they are there before anything is known

  const stars = (many) => many > 0 && make("span.given", { role: "img", "aria-label": `${many} of 5 stars` }, "★".repeat(Math.floor(many)) + (many % 1 ? "½" : ""));

  /** The same, to be clicked: the fourth star gives four. (One element for each song, as a list draws many.) */
  const rate = (many) => make("span.given.rate", { "aria-label": `${many} of 5 stars`, role: "img", title: "Click to give stars" }, "★".repeat(Math.floor(many)) + (many % 1 ? "½" : ""), make("i", {}, "☆".repeat(5 - Math.ceil(many))));

  class List {
    /** `rows`: the recordings of `store`. `headings`: a Map of a place in `rows` -> what stands above it.
     * `sort`: the order they are in; without it the columns do not offer any. `change`: of a list of one's own,
     * `move(from, to)` and `remove(lines)`. `all`: more than is shown, when `rows` are only the first of them: these are played. */
    constructor(page, store, rows, { columns, headings = new Map(), name, headed = true, sort, change, all = rows } = {}) {
      Object.assign(this, { page, store, rows, name, sort, change, all });
      this.wanted = columns.filter((column) => COLUMNS[column] && (!COLUMNS[column].told || store.told.has(column) || (store.service && GIVEN.has(column))));
      this.lines = headings.size ? [] : rows; // each a row, or a heading
      if (headings.size) {
        rows.forEach((row, k) => {
          if (headings.has(k)) this.lines.push(headings.get(k));
          this.lines.push(row);
        });
      }
      this.chosen = -1; // the line the keys are at
      this.picked = new Set(); // the lines that are chosen: that one, or several
      this.id = `list${(List.many = (List.many ?? 0) + 1)}`;
      this.head = headed && make("div.song.head", { role: "row" });
      this.block = new qaudio.Rows(page.middle, { count: this.lines.length, height: HIGH, draw: (line) => this.line(line), about: { role: "rowgroup" } });
      this.element = make("div.list", {
        role: "grid", tabindex: "0", "aria-label": name, "aria-rowcount": String(this.lines.length),
        onkeydown: (event) => this.key(event), onclick: (event) => this.clicked(event), ondblclick: (event) => this.twice(event),
        oncontextmenu: (event) => this.asked(event), "aria-multiselectable": "true", "data-hold": change && "list",
        onpointerdown: (event) => {
          const line = this.at(event);
          if (typeof this.lines[line] === "number") this.block.hold(event, line, change?.move, () => this.lift(line));
        },
      }, this.head && make("div.heads", { role: "rowgroup" }, this.head), this.block.element);
    }

    measure() {
      const wide = this.element.clientWidth;
      if (wide !== this.wide) {
        this.wide = wide;
        this.columns = this.wanted.filter((column) => wide >= (COLUMNS[column].least ?? 0));
        this.element.style.setProperty("--columns", [...this.columns.map((column) => COLUMNS[column].wide), "1.6rem"].join(" "));
        this.head && this.head.replaceChildren(...this.columns.map((column) => this.above(column)));
        this.block.measure();
        this.block.again();
      }
      this.block.measure();
    }

    place() {
      this.block.place();
    }

    /** What stands above a column. A click sorts by it, another the other way round, a third not at all. */
    above(column) {
      const { title, right, told } = COLUMNS[column];
      const [by, back] = qaudio.sort.read(this.sort) ?? [];
      const sorted = by === column && (back ? "descending" : "ascending");
      const [first, then] = told ? [`-${column}`, column] : [column, `-${column}`];
      const next = by !== column ? first : this.sort === first ? then : undefined;
      const inside = this.sort === undefined ? title : make("button", { type: "button", "data-hold": column, onclick: () => this.page.go(this.store, { ...this.page.state, sort: next }) }, title);
      return make(`span${right ? ".right" : ""}`, { role: "columnheader", "aria-sort": sorted }, inside);
    }

    /** Scroll to a recording. */
    jump(line) {
      this.block.jump(line, this.head ? HIGH : 0);
    }

    line(line) {
      const { store, page } = this;
      const row = this.lines[line];
      const about = { role: "row", id: `${this.id}-${line}`, "aria-rowindex": String(line + 1) };
      if (typeof row === "string") return make("div.heading", about, make("span", { role: "gridcell" }, row));
      const cells = this.columns.map((column) => {
        const { cell, right } = COLUMNS[column];
        const inside = column === "title" ? this.title(row) : cell(store, row, page, line);
        if (column !== this.columns[0]) return make(`span.cell.${column}${right ? ".right" : ""}`, { role: "gridcell" }, inside);
        const play = make("button.now", { type: "button", tabindex: "-1", "aria-label": `Play ${store.title(row)}` }, qaudio.icon("play"));
        return make(`span.cell.first${right ? ".right" : ""}`, { role: "gridcell" }, make("span.said", {}, inside), play);
      });
      const more = make("span.cell.more", { role: "gridcell" }, make("button.round", { type: "button", tabindex: "-1", "aria-label": `More for ${store.title(row)}`, "aria-haspopup": "menu" }, qaudio.icon("more")));
      const element = make("div.song", { ...about, "aria-selected": String(this.picked.has(line)) }, cells, more);
      element.classList.toggle("chosen", this.picked.has(line));
      element.classList.toggle("at", line === this.chosen);
      element.classList.toggle("playing", page.isCurrent(store, row));
      return element;
    }

    /** The title, with the guests; beneath it the artist, where there is no column for it. */
    title(row) {
      const { store, page } = this;
      const guests = store.who(row, "guest");
      const artist = !this.columns.includes("artist") && this.wanted.includes("artist") && page.links(store, store.who(row, "artist"));
      return [make("span.name", {}, store.title(row)), guests.length > 0 && make("span.guests", {}, " with ", page.links(store, guests)), artist && make("span.by", {}, artist)];
    }

    /** What plays is another now. */
    marked() {
      if (this.columns?.includes("heard")) return this.block.again();
      for (const [line, element] of this.block.drawn) if (typeof this.lines[line] !== "string") element.classList.toggle("playing", this.page.isCurrent(this.store, this.lines[line]));
    }

    /** Something is known now that a column shows. */
    told(column) {
      if (this.columns?.includes(column)) this.block.again();
    }

    // --- choosing and playing ---

    /** Go to a line. It alone is chosen then; `how` is `many` for one more, or one less, and `until` for all up to
     * it from the last one that was chosen without. */
    choose(line, reveal = true, how) {
      const step = line < this.chosen ? -1 : 1;
      line = Math.max(0, Math.min(this.lines.length - 1, line));
      if (typeof this.lines[line] === "string") line += line + step < 0 ? 1 : step;
      if (typeof this.lines[line] === "string" || line >= this.lines.length) return;
      this.chosen = line;
      if (how === "until") {
        const [from, to] = [this.from ?? line, line].sort((a, b) => a - b);
        this.picked = new Set();
        for (let k = from; k <= to; k++) if (typeof this.lines[k] !== "string") this.picked.add(k);
      } else {
        this.from = line;
        if (how !== "many") this.picked = new Set([line]);
        else if (!this.picked.delete(line)) this.picked.add(line);
      }
      if (reveal) this.block.reveal(line, this.head ? HIGH : 0);
      for (const [other, element] of this.block.drawn) {
        element.classList.toggle("chosen", this.picked.has(other));
        element.classList.toggle("at", other === line);
        element.setAttribute("aria-selected", String(this.picked.has(other)));
      }
      this.element.setAttribute("aria-activedescendant", `${this.id}-${line}`);
    }

    /** Play the whole list, from one of its lines. */
    play(line) {
      if (typeof this.lines[line] !== "number") return;
      const before = this.lines === this.rows ? 0 : this.lines.slice(0, line).filter((one) => typeof one === "string").length;
      this.page.play(this.store, this.all, line - before);
    }

    /** The recordings that are chosen, as they stand in the list. */
    get several() {
      return Uint32Array.from([...this.picked].sort((a, b) => a - b), (line) => this.lines[line]);
    }

    /** A line is dragged: take it along, and with it the others when it is one of several that are chosen. */
    lift(line) {
      if (!this.picked.has(line)) this.choose(line, false);
      return qaudio.carry(this.page, this.store, this.several, Boolean(this.change));
    }

    /** Show what can be done with the chosen ones. */
    asked(event, at) {
      if (event.target.closest("a")) return;
      let line = this.at(event);
      if (line < 0) line = this.chosen; // (the menu key: the list itself is asked)
      if (line < 0 || typeof this.lines[line] === "string") return;
      event.preventDefault();
      if (!this.picked.has(line)) this.choose(line, false);
      const element = this.block.drawn.get(line);
      const remove = this.change && ["Remove from this playlist", () => this.change.remove([...this.picked])];
      this.page.menuFor(this.store, this.several, at ?? (event.target === this.element ? element : { x: event.clientX, y: event.clientY }), { play: () => this.play(line), remove });
    }

    at(event) {
      const element = event.target.closest?.(".song[id], .heading");
      return element && this.element.contains(element) ? Number(element.id.split("-")[1]) : -1;
    }

    clicked(event) {
      const line = this.at(event);
      if (line < 0 || event.target.closest("a")) return;
      const more = event.target.closest(".more button");
      if (more) return this.asked(event, more);
      const stars = event.target.closest(".rate");
      if (stars) {
        const { left, width } = stars.getBoundingClientRect();
        const many = Math.max(1, Math.min(5, Math.ceil(((event.clientX - left) / width) * 5)));
        const row = this.lines[line];
        return this.page.give(this.store, [row], this.store.stars[row] === many ? 0 : many); // (the same once more takes them away)
      }
      const how = event.shiftKey ? "until" : event.ctrlKey || event.metaKey ? "many" : undefined;
      if (how) return this.choose(line, false, how);
      if (event.target.closest(".now") || root.matchMedia("(pointer: coarse)").matches) return this.play(line);
      this.choose(line, false);
    }

    twice(event) {
      const line = this.at(event);
      if (line >= 0 && !event.target.closest("a, button, .rate")) this.play(line);
    }

    key(event) {
      if (event.target !== this.element) return;
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
      if (event.altKey) {
        const to = this.chosen + step;
        if (!this.change || !step || this.chosen < 0 || to < 0 || to >= this.lines.length) return;
        this.change.move(this.chosen, to);
        return event.preventDefault();
      }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "a") {
        this.from = 0;
        this.choose(this.lines.length - 1, false, "until");
        return event.preventDefault();
      }
      if (event.ctrlKey || event.metaKey) return;
      const screen = Math.max(1, Math.floor(this.page.middle.clientHeight / HIGH) - 2);
      const steps = { ArrowDown: 1, ArrowUp: -1, PageDown: screen, PageUp: -screen, Home: -Infinity, End: Infinity };
      if (event.key in steps) this.choose(this.chosen < 0 ? (event.key === "End" ? Infinity : 0) : this.chosen + steps[event.key], true, event.shiftKey ? "until" : undefined);
      else if (this.change && ["Delete", "Backspace"].includes(event.key) && this.picked.size) this.change.remove([...this.picked]);
      else if (this.store.service && /^[0-5]$/.test(event.key) && this.picked.size) this.page.give(this.store, this.several, Number(event.key));
      else if (event.key === "Enter" && this.picked.size > 1) this.page.play(this.store, this.several);
      else if (event.key === "Enter" && this.chosen >= 0) this.play(this.chosen);
      else return;
      event.preventDefault();
    }
  }

  List.COLUMNS = COLUMNS;
  qaudio.List = List;
})(typeof window === "undefined" ? globalThis : window);
