// The queue, on the right: what was played, what plays and what comes. With a click one plays; it is
// moved by hand, or with Alt and the arrows, and removed with its button or the Delete key.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;
  const HIGH = 52;

  class Coming {
    constructor(page) {
      this.page = page;
      this.store = page.now; // whose queue it shows
      this.at = -1; // the line the keys are at
      this.said = make("p.quiet");
      this.save = make("button.button", { type: "button", title: "Save the queue as a playlist", onclick: () => page.makeList(this.store, { rows: this.queue.entries.map(({ item }) => item) }) }, "Save");
      this.clear = make("button.button", { type: "button", onclick: () => page.clearQueue(this.store) }, "Clear");
      this.scroller = make("div.entries", {
        role: "listbox", tabindex: "0", "aria-label": "Queue", onkeydown: (event) => this.key(event), onclick: (event) => this.clicked(event),
        onpointerdown: (event) => {
          const line = this.lineOf(event);
          if (line >= 0 && !event.target.closest("button")) this.rows.hold(event, line, (from, to) => page.moveQueued(this.store, from, to));
        },
      });
      this.scroller.addEventListener("scroll", () => (this.rows.measure(), this.rows.place()), { passive: true });
      this.element = make("aside.coming", { "aria-label": "What comes next", hidden: true },
        make("header", {}, make("div", {}, make("h2", {}, "Queue"), this.said), this.save, this.clear, make("button.round", { type: "button", "aria-label": "Hide the queue", title: "Hide", onclick: () => page.toggleQueue(false) }, "×")),
        (this.whose = make("div.whose", { role: "group", "aria-label": "Whose queue", hidden: true })), this.scroller);
      new ResizeObserver(() => this.rows && !this.element.hidden && (this.rows.measure(), this.rows.place())).observe(this.scroller);
    }

    get queue() {
      return this.store.queue;
    }

    /** Each vault has a queue. Where there are several with something in them, one can look at each. */
    choices() {
      const some = this.page.stores.filter((store) => store.queue.size);
      if (some.length && !this.queue.size) [this.store] = some;
      this.whose.hidden = some.length < 2;
      this.whose.replaceChildren(...(some.length < 2 ? [] : some).map((store) =>
        make("button", { type: "button", "aria-pressed": String(store === this.store), onclick: () => ((this.store = store), (this.at = -1), this.show(), (this.scroller.scrollTop = store.queue.at * HIGH)) }, store.said.title)));
    }

    /** The queue changed. `follow`: another song plays, which is to be seen. */
    show(follow = false) {
      if (this.element.hidden) return;
      if (follow) this.store = this.page.now;
      this.choices();
      const { queue } = this;
      const { entries } = queue;
      const left = entries.length - queue.at - 1;
      this.said.textContent = !entries.length ? "Nothing is in it" : left > 0 ? `${qaudio.number(left)} to come` : "This is the last";
      this.save.disabled = !entries.length;
      this.clear.disabled = left < 1 && queue.at < 1;
      const top = this.scroller.scrollTop;
      this.at = Math.min(this.at, entries.length - 1);
      this.rows = new qaudio.Rows(this.scroller, { count: entries.length, height: HIGH, draw: (line) => this.line(line), about: { role: "presentation" } });
      this.scroller.replaceChildren(this.rows.element);
      this.scroller.scrollTop = follow ? Math.max(0, queue.at * HIGH) : top;
      this.rows.measure();
      this.rows.place();
    }

    line(line) {
      const { queue, store } = this;
      const row = queue.entries[line].item;
      const place = line === queue.at ? ".playing" : line < queue.at ? ".past" : "";
      const by = store.who(row, store.said.centre).map((name) => store.names.name[name]).join(", ");
      return make(`div.entry-line${place}${line === this.at ? ".at" : ""}`, { role: "option", id: `coming-${line}`, "aria-selected": String(line === queue.at) },
        qaudio.picture(store.picture(store.cover(row)), store.title(row)),
        make("span.words", {}, make("span.name", {}, store.title(row)), make("span.by", {}, by)),
        make("span.time", {}, qaudio.time(store.length[row])),
        line !== queue.at && make("button.gone", { type: "button", tabindex: "-1", "aria-label": `Remove ${store.title(row)}`, title: "Remove" }, "×"));
    }

    lineOf(event) {
      const one = event.target.closest(".entry-line");
      return one ? Number(one.id.split("-")[1]) : -1;
    }

    clicked(event) {
      const line = this.lineOf(event);
      if (line < 0) return;
      if (event.target.closest(".gone")) this.page.unqueue(this.store, line);
      else this.page.playQueued(this.store, line);
    }

    go(line) {
      this.at = Math.max(0, Math.min(this.queue.size - 1, line));
      this.rows.reveal(this.at);
      for (const [other, one] of this.rows.drawn) one.classList.toggle("at", other === this.at);
      this.scroller.setAttribute("aria-activedescendant", `coming-${this.at}`);
    }

    key(event) {
      const { page, at, queue, store } = this;
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
      if (!queue.size || event.ctrlKey || event.metaKey) return;
      if (step && event.altKey) {
        const to = at + step;
        if (at < 0 || to < 0 || to >= queue.size) return;
        page.moveQueued(store, at, to);
        this.go(to);
      } else if (event.altKey) return;
      else if (step) this.go(at < 0 ? queue.at : at + step);
      else if (event.key === "Home" || event.key === "End") this.go(event.key === "Home" ? 0 : Infinity);
      else if (event.key === "Enter" && at >= 0) page.playQueued(store, at);
      else if ((event.key === "Delete" || event.key === "Backspace") && at >= 0) page.unqueue(store, at);
      else return;
      event.preventDefault();
      event.stopPropagation();
    }
  }

  qaudio.Coming = Coming;
})(typeof window === "undefined" ? globalThis : window);
