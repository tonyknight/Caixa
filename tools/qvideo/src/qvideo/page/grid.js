// Any number of videos as stills, side by side, beneath headings: the days of a year, the years of a person. Those with few
// videos stand beside each other. Only the lines near the screen are in the page.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;
  const { GAP, WORDS, WIDE } = qvideo.Tiles;
  const HEAD = 46; // pixels of a heading
  const BEYOND = 0.5; // screens drawn above and below what is seen

  const head = ({ title, address, said }) => make("h2.of", {}, address ? make("a", { href: address }, title) : title, said && make("span.quiet", {}, said));

  class Grid {
    /** `rows`: the videos of `store`. `headings`: `[{ at, title, address, said }]`, `at` the place in `rows` each stands above, in order.
     * `within`: what they have in common, which is not said beneath each: "artist", "day", or a tag. `all`: more than is shown, of which
     * `rows` begin at the place `from`: these are played. `lines`: how many lines there may be. */
    constructor(page, store, rows, { name, headings = [], within, least = 220, all = rows, from = 0, lines = Infinity } = {}) {
      Object.assign(this, { page, store, rows, headings, within, least, all, from, most: lines });
      this.drawn = new Map(); // a line -> its element, without a gap between them
      this.element = make("div.grid", { role: "group", "aria-label": name, onclick: (event) => this.clicked(event), oncontextmenu: (event) => this.asked(event, { x: event.clientX, y: event.clientY }), onpointermove: (event) => this.pointed(event), onpointerleave: () => this.away(), onpointerdown: (event) => this.held(event) });
      this.steps = new qvideo.Steps(this, ".clip > a, h2 a");
    }

    get many() {
      return this.rows.length;
    }

    /** How many stand in a line, and where each line begins: anew when the page has another width. */
    measure() {
      const wide = this.element.clientWidth;
      if (wide !== this.wide) this.lay(wide);
      const { top, height } = this.page.middle.getBoundingClientRect();
      const above = top - this.element.getBoundingClientRect().top;
      this.range = [this.lineAt(above - BEYOND * height), this.lineAt(above + (1 + BEYOND) * height) + 1];
    }

    lay(wide) {
      const { rows, headings } = this;
      this.wide = wide;
      this.across = Math.max(wide < 420 ? 1 : 2, Math.floor((wide + GAP) / (this.least + GAP)));
      this.element.style.setProperty("--across", this.across);
      const high = Math.round(((wide - GAP * (this.across - 1)) / this.across) * WIDE) + WORDS + GAP;
      this.lines = []; // `[its first video, the one after its last]`, or a heading; or several, `{ at, short }`, with their videos in one line
      this.tops = [];
      let top = 0;
      const put = (line, height) => (this.lines.push(line), this.tops.push(top), (top += height));
      const some = (from, to) => {
        for (let k = from; k < to; k += this.across) if (this.lines.length < this.most) put([k, Math.min(k + this.across, to)], high);
      };
      some(0, headings[0]?.at ?? rows.length);
      headings.forEach((heading, k) => {
        const [from, to] = [heading.at, headings[k + 1]?.at ?? rows.length];
        const last = this.lines.at(-1);
        if (last?.short && to - last.at <= this.across) last.short.push({ heading, from, to });
        else if (to - from <= this.across) put({ at: from, short: [{ heading, from, to }] }, HEAD + high);
        else {
          put(heading, HEAD);
          some(from, to);
        }
      });
      this.tops.push(Math.max(0, top - (rows.length ? GAP : 0)));
      this.element.style.height = `${this.tops.at(-1)}px`;
      for (const one of this.drawn.values()) one.remove();
      this.drawn.clear();
    }

    /** The line that is at this height; the first or the last beyond them. */
    lineAt(height) {
      let [low, high] = [0, this.lines.length - 1];
      while (low < high) {
        const middle = (low + high + 1) >> 1;
        if (this.tops[middle] <= height) low = middle;
        else high = middle - 1;
      }
      return low;
    }

    place() {
      const { drawn, element } = this;
      const [from, to] = this.lines.length ? this.range : [0, 0];
      let other = false;
      for (const [line, one] of drawn) {
        if (line >= from && line < to) continue;
        one.remove();
        drawn.delete(line);
      }
      const put = (line, how) => {
        const one = this.line(line);
        one.style.top = `${this.tops[line]}px`;
        drawn.set(line, one);
        element[how](one);
        other = true;
      };
      const first = drawn.size ? Math.min(...drawn.keys()) : to;
      for (let line = first - 1; line >= from; line--) put(line, "prepend");
      for (let line = first; line < to; line++) if (!drawn.has(line)) put(line, "append");
      if (other) this.steps.settle(!from);
    }

    line(line) {
      const one = this.lines[line];
      if (Array.isArray(one)) return make("div.line", {}, this.clips(...one));
      if (!one.short) return head(one);
      const part = ({ heading, from, to }) => {
        const section = make("section", {}, head(heading), this.clips(from, to));
        section.style.setProperty("--many", to - from);
        return section;
      };
      return make("div.line.short", {}, one.short.map(part));
    }

    clips(from, to) {
      return Array.from({ length: to - from }, (_, k) => qvideo.clip(this.page, this.store, this.rows[from + k], { within: this.within, at: from + k }));
    }

    /** Scroll until a video is at the top; one beneath a heading, with it. */
    jump(at) {
      const line = this.lines.findLastIndex((one) => (Array.isArray(one) ? one[0] : one.at) <= at);
      const above = this.lines[line - 1];
      const head = Array.isArray(this.lines[line]) && above && !Array.isArray(above) && !above.short ? line - 1 : line;
      const { middle } = this.page;
      middle.scrollTop += this.element.getBoundingClientRect().top + this.tops[head] - middle.getBoundingClientRect().top;
      this.measure();
      this.place();
    }

    /** What plays is another now. */
    marked() {
      for (const one of this.element.querySelectorAll(".clip")) one.classList.toggle("playing", this.page.isCurrent(this.store, this.rows[Number(one.dataset.at)]));
    }

    /** The pointer is over a still: the pictures of its strip, one after another from left to right. */
    pointed({ target, clientX, pointerType }) {
      const still = pointerType === "mouse" && target.closest(".clip .with");
      const row = still && this.rows[Number(still.closest(".clip").dataset.at)];
      const strip = still && this.store.still(row, "strip");
      if (this.strip?.parentElement !== still) this.away();
      if (!strip) return;
      const { left, width } = still.getBoundingClientRect();
      const many = this.store.pictures[row] - 1;
      const k = Math.max(0, Math.min(many - 1, Math.floor(((clientX - left) / width) * many)));
      this.strip ??= still.insertBefore(qvideo.strip(strip, many), still.lastChild);
      this.strip.style.setProperty("--at", k);
    }

    away() {
      this.strip?.remove();
      this.strip = undefined;
    }

    clicked(event) {
      const clip = event.target.closest(".clip");
      const button = event.target.closest(".asks");
      if (button) return this.asked(event, button);
      if (!clip || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return; // (the browser opens it in a new tab, or window)
      event.preventDefault();
      this.page.play(this.store, this.all, this.from + Number(clip.dataset.at));
    }

    /** A still is held with the mouse: it can be taken to a playlist. */
    held(event) {
      const clip = event.target.closest(".clip");
      if (!clip || event.target.closest("button")) return;
      const row = this.rows[Number(clip.dataset.at)];
      qvideo.Rows.prototype.hold.call(this, event, 0, null, () => (this.away(), qvideo.carry(this.page, this.store, [row])));
    }

    /** What can be done with a video, beside it. */
    asked(event, at) {
      const clip = event.target.closest(".clip");
      if (!clip) return;
      event.preventDefault();
      const k = Number(clip.dataset.at);
      this.page.menuFor(this.store, [this.rows[k]], at, { play: () => this.page.play(this.store, this.all, this.from + k) });
    }
  }

  /** The pictures of a strip in one frame: `--at` says which of them is seen. */
  qvideo.strip = (address, many) => {
    const strip = make("span.strip", { "aria-hidden": "true" }, make("img", { src: address, alt: "" }), make("i"));
    strip.style.setProperty("--many", many);
    return strip;
  };

  /** How far one came in a video that goes on where it was left. */
  function far(store, row) {
    if (!store.place[row]) return null;
    const line = make("span.far", {}, make("span"));
    line.style.setProperty("--at", Math.min(1, store.place[row] / store.length[row]));
    return line;
  }

  /** One video as a still, with how long it is, its name, and what else is known. `at`: its place in its list. */
  qvideo.clip = (page, store, row, { within, at } = {}) => {
    const [name, more] = qvideo.said(store, row, within);
    const link = make("a", { href: page.address(store, { video: store.mark(row) }), title: name }, make("span.with", {}, qvideo.picture(store.still(row), name, ".wide"), far(store, row), make("span.long", {}, qvideo.time(store.length[row]))), make("span.name", {}, name), make("span.more", {}, more));
    const clip = make("div.clip", { "data-at": at }, link, make("button.round.asks", { type: "button", tabindex: "-1", "aria-label": `More: ${name}`, title: "More", "aria-haspopup": "menu" }, qvideo.icon("more")));
    clip.classList.toggle("playing", page.isCurrent(store, row));
    return clip;
  };

  /** What stands beneath a still: its name, and the rest, without what all in the list have in common. */
  qvideo.said = (store, row, within) => {
    const { names, tags } = store;
    if (!store.byDay) {
      const year = Math.floor(store.date[row] / 10000);
      const guests = store.who(row, "guest").map((name) => names.name[name]);
      return [store.title(row) + (guests.length ? ` with ${guests.join(", ")}` : ""), [within !== "artist" && store.who(row, "artist").map((name) => names.name[name]).join(", "), year, store.notes.get(row)].filter(Boolean).join(" · ")];
    }
    const [own, clock] = [store.own(row), qvideo.clock(store.time[row])];
    const who = store.tagsOf(row).filter((tag) => tag !== within).map((tag) => tags.name[tag]).join(", ");
    const said = [own, who, within !== "day" && qvideo.day(store.date[row]), clock].filter(Boolean);
    return said.length ? [said[0], said.slice(1).join(" · ")] : [store.stem(row), ""];
  };

  qvideo.Grid = Grid;
})(typeof window === "undefined" ? globalThis : window);
