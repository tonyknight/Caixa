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
      this.at = -1; // the line the keys are at
      this.said = make("p.quiet");
      this.clear = make("button.button", { type: "button", onclick: () => page.clearQueue() }, "Clear");
      this.scroller = make("div.entries", {
        role: "listbox", tabindex: "0", "aria-label": "Queue", onkeydown: (event) => this.key(event), onclick: (event) => this.clicked(event),
        onpointerdown: (event) => this.held(event),
      });
      this.scroller.addEventListener("scroll", () => (this.rows.measure(), this.rows.place()), { passive: true });
      this.mark = make("div.drop", { hidden: true });
      this.element = make("aside.coming", { "aria-label": "What comes next", hidden: true },
        make("header", {}, make("div", {}, make("h2", {}, "Queue"), this.said), this.clear, make("button.round", { type: "button", "aria-label": "Hide the queue", title: "Hide", onclick: () => page.toggleQueue(false) }, "×")),
        this.scroller);
      new ResizeObserver(() => this.rows && !this.element.hidden && (this.rows.measure(), this.rows.place())).observe(this.scroller);
    }

    /** The queue changed. `follow`: another song plays, which is to be seen. */
    show(follow = false) {
      if (this.element.hidden) return;
      const { queue } = this.page;
      const { entries } = queue;
      const left = entries.length - queue.at - 1;
      this.said.textContent = !entries.length ? "Nothing is in it" : left > 0 ? `${qaudio.number(left)} to come` : "This is the last";
      this.clear.disabled = left < 1 && queue.at < 1;
      const top = this.scroller.scrollTop;
      this.at = Math.min(this.at, entries.length - 1);
      this.rows = new qaudio.Rows(this.scroller, { count: entries.length, height: HIGH, draw: (line) => this.line(line), about: { role: "presentation" } });
      this.scroller.replaceChildren(this.rows.element, this.mark);
      this.scroller.scrollTop = follow ? Math.max(0, queue.at * HIGH) : top;
      this.rows.measure();
      this.rows.place();
    }

    line(line) {
      const { queue } = this.page;
      const { store, row } = this.page.song(queue.entries[line].item);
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
      if (line < 0 || this.moved) return;
      if (event.target.closest(".gone")) this.page.unqueue(line);
      else this.page.playQueued(line);
    }

    go(line) {
      this.at = Math.max(0, Math.min(this.page.queue.size - 1, line));
      this.rows.reveal(this.at);
      for (const [other, one] of this.rows.drawn) one.classList.toggle("at", other === this.at);
      this.scroller.setAttribute("aria-activedescendant", `coming-${this.at}`);
    }

    key(event) {
      const { page, at } = this;
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
      if (!page.queue.size || event.ctrlKey || event.metaKey) return;
      if (step && event.altKey) {
        const to = at + step;
        if (at < 0 || to < 0 || to >= page.queue.size) return;
        page.moveQueued(at, to);
        this.go(to);
      } else if (event.altKey) return;
      else if (step) this.go(at < 0 ? page.queue.at : at + step);
      else if (event.key === "Home" || event.key === "End") this.go(event.key === "Home" ? 0 : Infinity);
      else if (event.key === "Enter" && at >= 0) page.playQueued(at);
      else if ((event.key === "Delete" || event.key === "Backspace") && at >= 0) page.unqueue(at);
      else return;
      event.preventDefault();
      event.stopPropagation();
    }

    /** Held with the mouse, and moved: it goes where a line shows. */
    held(event) {
      const from = this.lineOf(event);
      this.moved = false;
      if (from < 0 || event.button || event.pointerType === "touch" || event.target.closest("button")) return;
      let to = from;
      const place = (y) => Math.max(0, Math.min(this.page.queue.size, Math.round((y - this.scroller.getBoundingClientRect().top + this.scroller.scrollTop) / HIGH)));
      const move = ({ clientY }) => {
        if (!this.moved && Math.abs(clientY - event.clientY) < 6) return;
        this.moved = true;
        to = place(clientY);
        this.mark.hidden = false;
        this.mark.style.top = `${to * HIGH}px`;
        const { top, bottom } = this.scroller.getBoundingClientRect();
        if (clientY < top + 30) this.scroller.scrollTop -= 12;
        else if (clientY > bottom - 30) this.scroller.scrollTop += 12;
      };
      const end = (how) => {
        for (const name of ["pointerup", "pointercancel"]) document.removeEventListener(name, end);
        document.removeEventListener("pointermove", move);
        this.mark.hidden = true;
        if (this.moved && how.type === "pointerup" && to !== from && to !== from + 1) this.page.moveQueued(from, to > from ? to - 1 : to);
      };
      document.addEventListener("pointermove", move);
      for (const name of ["pointerup", "pointercancel"]) document.addEventListener(name, end);
    }
  }

  qaudio.Coming = Coming;
})(typeof window === "undefined" ? globalThis : window);
