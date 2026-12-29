// Videos in an order of their own, a line for each: a playlist. With a click one plays, and the rest follows. Where the order can be
// changed, a line is moved by hand, or with Alt and the arrows, and taken off with its button or the Delete key.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;
  const HIGH = 74;

  /** A video as a line: its still, its name, how long it is. `gone`: what its button does to it, in a word. */
  qvideo.line = (store, row, { id, about = {}, before, gone } = {}) => {
    const [name, by] = qvideo.said(store, row);
    return make("div.entry-line", { role: "option", id, ...about }, before, qvideo.picture(store.still(row), name, ".wide"),
      make("span.words", {}, make("span.name", {}, name), make("span.by", {}, by)),
      gone && make("button.gone", { type: "button", tabindex: "-1", "aria-label": `${gone} ${name}`, title: gone }, "×"),
      make("span.time", {}, qvideo.time(store.length[row])));
  };

  /** What the keys do in a list of lines: `at` is the line they are at, of `count`; `go`, `move`, `take` (off) and `play` what is done. */
  qvideo.lineKeys = (event, { at, count, first = 0, go, move, take, play }) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (!count || event.ctrlKey || event.metaKey) return;
    if (step && event.altKey) {
      const to = at + step;
      if (!move || at < 0 || to < 0 || to >= count) return;
      move(at, to);
    } else if (event.altKey) return;
    else if (step) go(at < 0 ? first : at + step);
    else if (event.key === "Home" || event.key === "End") go(event.key === "Home" ? 0 : count - 1);
    else if (event.key === "Enter" && at >= 0) play(at);
    else if (take && (event.key === "Delete" || event.key === "Backspace") && at >= 0) take(at);
    else return;
    event.preventDefault();
    event.stopPropagation();
  };

  class Lines {
    /** `rows`: the videos of `store`. `change`: `{ move(from, to), take(at) }`, where that can be done. */
    constructor(page, store, rows, { name, change }) {
      Object.assign(this, { page, store, every: rows, change, at: -1 });
      this.rows = new qvideo.Rows(page.middle, { count: rows.length, height: HIGH, draw: (line) => this.line(line), about: { role: "presentation" } });
      this.element = make("div.lines", {
        role: "listbox", tabindex: "0", "aria-label": name, "data-hold": "lines", onkeydown: (event) => this.key(event), onclick: (event) => this.clicked(event),
        oncontextmenu: (event) => this.asked(event, { x: event.clientX, y: event.clientY }),
        onpointerdown: (event) => {
          const line = this.lineOf(event);
          if (line >= 0 && !event.target.closest("button")) this.rows.hold(event, line, change?.move, () => qvideo.carry(page, store, [rows[line]], true));
        },
      }, this.rows.element);
    }

    measure() {
      this.rows.measure();
    }

    place() {
      this.rows.place();
    }

    line(line) {
      const row = this.every[line];
      const { page, store } = this;
      const one = qvideo.line(store, row, { id: `line-${line}`, before: make("span.nth", {}, qvideo.number(line + 1)), gone: this.change && "Take off", about: { "aria-selected": String(line === this.at) } });
      one.classList.toggle("playing", page.isCurrent(store, row));
      one.classList.toggle("at", line === this.at);
      one.lastChild.before(make("button.round.asks", { type: "button", tabindex: "-1", "aria-label": `More: ${store.title(row)}`, title: "More", "aria-haspopup": "menu" }, qvideo.icon("more")));
      return one;
    }

    marked() {
      this.rows.again();
    }

    lineOf(event) {
      const one = event.target.closest(".entry-line");
      return one ? Number(one.id.split("-")[1]) : -1;
    }

    play(line) {
      this.page.play(this.store, this.every, line);
    }

    clicked(event) {
      const line = this.lineOf(event);
      const button = event.target.closest(".asks");
      if (button) return this.asked(event, button);
      if (line < 0) return;
      if (event.target.closest(".gone")) this.change.take(line);
      else this.play(line);
    }

    asked(event, at) {
      const line = this.lineOf(event);
      if (line < 0) return;
      event.preventDefault();
      this.page.menuFor(this.store, [this.every[line]], at, { play: () => this.play(line), more: this.change ? [["Take off this playlist", () => this.change.take(line)]] : [] });
    }

    /** Bring the keys to a line. */
    choose(line) {
      this.at = Math.max(0, Math.min(this.every.length - 1, line));
      this.rows.reveal(this.at);
      this.rows.again();
      this.element.setAttribute("aria-activedescendant", `line-${this.at}`);
    }

    key(event) {
      if (event.target !== this.element) return;
      const { change } = this;
      qvideo.lineKeys(event, { at: this.at, count: this.every.length, go: (line) => this.choose(line), move: change?.move, take: change?.take, play: (line) => this.play(line) });
    }
  }

  qvideo.Lines = Lines;
})(typeof window === "undefined" ? globalThis : window);
