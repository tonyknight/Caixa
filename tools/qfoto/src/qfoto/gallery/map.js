// The map: the photos of the query where they were taken. Photos near each other are one mark, which
// opens as the map comes closer; a click on a mark goes to its photos.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const { make } = qfoto;
  const { across, down, latitude, longitude } = qfoto.Marks;
  const STEP = 90; // pixels an arrow key moves the map
  const AROUND = 0.25; // of the screen, on each side: marks that are there before they are seen
  const [TOWNS, NEAR] = [9, 15]; // the zoom of the small map: the towns around, or the streets
  const PICTURES = 6; // of marks, asked for in one frame

  class MapView {
    /** `photos(part)` shows the photos an `area:` or `missing:` finds. */
    constructor(store, world, { photos, thumbs = ".qfoto/thumbs" }) {
      Object.assign(this, { store, photos, thumbs });
      this.at = { x: 0.5, y: 0.4, zoom: 2 };
      this.kept = new Map(); // a query -> where the map was
      this.chart = new qfoto.Chart(world, (all) => this.move(all));
      this.layer = make("div.marks");
      const button = (label, text, onclick) => make("button.button", { type: "button", "aria-label": label, title: label, onclick }, text);
      this.these = make("button.button", { type: "button", onclick: () => photos({ field: "area", values: this.area() }) });
      this.said = make("p", { role: "status" });
      this.foot = make("div.foot", {}, this.said, this.these);
      this.element = make("div.map", { tabindex: "0", role: "region", "aria-label": "Map", hidden: true },
        this.chart.element, this.layer,
        make("div.tools", {}, button("Closer", "+", () => this.closer(1)), button("Further away", "−", () => this.closer(-1)), button("All these photos", "Fit", () => this.fit(true))),
        this.foot,
        make("p.credit", {}, "Map made with Natural Earth", ...(world.streets ? [", streets © ", make("a", { href: "https://www.openstreetmap.org/copyright", target: "_blank", rel: "noreferrer" }, "OpenStreetMap contributors")] : [])));
      this.buttons = new Map(); // a mark's key -> its button
      this.pointers = new Map();
      this.listen();
      new root.ResizeObserver(() => this.shown && this.sized()).observe(this.element);
    }

    get shown() {
      return !this.element.hidden;
    }

    /** Show these photos. The map stays where it was the last time these were shown. */
    show(rows, query) {
      if (this.query !== undefined) this.kept.set(this.query, { ...this.at });
      const same = this.rows === rows;
      this.query = query;
      this.element.hidden = false;
      if (!same) {
        this.rows = rows;
        this.marks = new qfoto.Marks(this.store, rows);
        this.laid = null;
        const [has, none] = [this.marks.rows.length, rows.length - this.marks.rows.length];
        const link = make("a", { href: "#", onclick: (event) => (event.preventDefault(), this.photos({ field: "missing", values: ["position"] })) }, `${qfoto.number(none)} without a position`);
        this.said.replaceChildren(has ? `${qfoto.number(has)} ${has === 1 ? "photo" : "photos"}` : "None of these photos has a position", ...(none && has ? [", ", link] : []));
      }
      [this.width, this.height] = [this.element.clientWidth, this.element.clientHeight];
      const before = this.kept.get(query);
      if (before) this.look(before);
      else if (!same) this.fit();
      this.move();
    }

    hide() {
      if (this.shown) this.kept.set(this.query, { ...this.at });
      this.element.hidden = true;
    }

    sized() {
      [this.width, this.height] = [this.element.clientWidth, this.element.clientHeight];
      this.laid = this.drawn = null;
      this.look(this.at);
    }

    // --- moving ---

    /** Go to a place, as far as the map allows: it fills its part of the page. */
    look({ x, y, zoom }) {
      const least = Math.log2(Math.max(this.width, this.height, 256) / 256);
      zoom = Math.max(least, Math.min(this.chart.closest, zoom));
      const half = this.height / 2 / (256 * 2 ** zoom);
      this.at = { x: x - Math.floor(x), y: Math.max(half, Math.min(1 - half, y)), zoom };
      this.move();
    }

    /** All the photos on the screen, not closer than a region, or than a few streets if they are there. */
    fit(slowly = false) {
      const { left, top, right, bottom } = this.marks.bounds() || { left: 0, top: 0.2, right: 1, bottom: 0.75 };
      const room = [Math.max(80, this.width - 140), Math.max(80, this.height - 190)];
      const zoom = Math.min(...[right - left, bottom - top].map((wide, k) => Math.log2(room[k] / 256 / Math.max(wide, 1e-9))), this.chart.world.streets ? 15 : 9);
      const to = { x: (left + right) / 2, y: (top + bottom) / 2, zoom };
      slowly ? this.glide(to) : this.look(to);
    }

    /** Closer by so many zooms, or further away; the place at `px`, `py` stays where it is. */
    closer(by, px = this.width / 2, py = this.height / 2, slowly = true) {
      const from = slowly && this.goal ? this.goal : this.at;
      const least = Math.log2(Math.max(this.width, this.height, 256) / 256);
      const zoom = Math.max(least, Math.min(this.chart.closest, from.zoom + by));
      const [before, after] = [from.zoom, zoom].map((z) => 256 * 2 ** z);
      const move = (value, pixels) => value + pixels / before - pixels / after;
      const to = { x: move(from.x, px - this.width / 2), y: move(from.y, py - this.height / 2), zoom };
      slowly ? this.glide(to) : this.look(to);
    }

    pan(right, below, slowly = true) {
      const from = slowly && this.goal ? this.goal : this.at;
      const scale = 256 * 2 ** from.zoom;
      const to = { x: from.x + right / scale, y: from.y + below / scale, zoom: from.zoom };
      slowly ? this.glide(to) : this.look(to);
    }

    /** Go there in a fifth of a second, or at once for those who asked their computer for less motion. */
    glide(to) {
      if (root.matchMedia("(prefers-reduced-motion: reduce)").matches) return this.look(to);
      const [from, start] = [{ ...this.at }, performance.now()];
      from.x += Math.round(to.x - from.x);
      this.goal = to;
      const step = () => {
        if (this.goal !== to) return;
        const part = Math.min(1, (performance.now() - start) / 200);
        const eased = 1 - (1 - part) ** 3;
        // Sideways it goes as the scale does, so that the place kept still is still all the way.
        const [a, b] = [2 ** -from.zoom, 2 ** -to.zoom];
        const zoom = from.zoom + (to.zoom - from.zoom) * eased;
        const moved = Math.abs(a - b) > 1e-12 ? (a - 2 ** -zoom) / (a - b) : eased;
        this.look({ x: from.x + (to.x - from.x) * moved, y: from.y + (to.y - from.y) * moved, zoom });
        if (part < 1) requestAnimationFrame(step);
        else this.goal = null;
      };
      step();
    }

    // --- drawing ---

    /** Draw in the next frame. `anew`: also what is drawn already. */
    move(anew = false) {
      this.anew ||= anew;
      if (this.frame || !this.shown) return;
      this.frame = requestAnimationFrame((now) => {
        this.frame = 0;
        if (!this.shown || !this.width) return;
        const moves = this.was !== this.at;
        this.was = this.at;
        const anew = this.paint();
        // On a slow computer the tiles wait for a while, so that moving goes first. Drawing all of it
        // anew is enough for one frame: new marks and their pictures come in the next.
        const behind = moves && now - this.last > 30 && now - this.last < 500;
        this.last = now;
        this.waited = behind ? (this.waited || 0) + 1 : 0;
        if (anew || this.waited % 4) this.chart.done || this.chart.again();
        else if (!this.chart.done) this.chart.more();
        this.lay(false, anew);
        anew ? this.move() : this.picture();
        if (!moves) return;
        clearTimeout(this.resting);
        this.resting = setTimeout(() => this.rest(), 120);
      });
    }

    /** The drawing is larger than the screen. While the map moves a little, the browser moves or
     * stretches it, which costs nothing; only when it comes to its edge, or to rest, it is drawn anew, and this
     * says so. While the map comes closer the drawing grows over the edges by itself, and is no larger. */
    paint() {
      const { at, drawn } = this;
      const { style } = this.chart.element;
      const scale = 256 * 2 ** at.zoom;
      if (drawn && !this.anew) {
        const by = 2 ** (at.zoom - drawn.zoom);
        const moved = [(drawn.x - at.x - Math.round(drawn.x - at.x)) * scale, (drawn.y - at.y) * scale];
        const covers = moved.every((away, k) => Math.abs(away) + [this.width, this.height][k] / 2 <= ([this.width, this.height][k] / 2 + this.room[k]) * by + 0.5);
        if (covers && by < 1.4) return (style.transform = `translate(${moved[0]}px, ${moved[1]}px) scale(${by})`), false;
      }
      const more = drawn && !this.anew && at.zoom > drawn.zoom ? 0 : 0.15;
      const room = (this.room = [this.width, this.height].map((size) => Math.ceil(size * more)));
      const [width, height] = [this.width + 2 * room[0], this.height + 2 * room[1]];
      Object.assign(style, { left: `${-room[0]}px`, top: `${-room[1]}px`, width: `${width}px`, height: `${height}px`, transform: "" });
      this.anew = false;
      this.drawn = at;
      this.chart.draw(at, width, height);
      return true;
    }

    /** What the screen shows, and `more` of its size around it. */
    seen(more = 0) {
      const scale = 256 * 2 ** this.at.zoom;
      const [w, h] = [((0.5 + more) * this.width) / scale, ((0.5 + more) * this.height) / scale];
      return { left: this.at.x - w, right: this.at.x + w, top: this.at.y - h, bottom: this.at.y + h };
    }

    /** Put the marks in their places. `later`: work out new ones in another frame, if they can wait. */
    lay(rests = false, later = false) {
      const { at, laid } = this;
      const zoom = Math.floor(at.zoom);
      const scale = 256 * 2 ** at.zoom;
      const { around, whole } = this;
      const by = (from) => [(from.x - at.x - Math.round(from.x - at.x)) * scale, (from.y - at.y) * scale];
      const far = around && by(around).some((moved, k) => Math.abs(moved) > [this.width, this.height][k] * AROUND * 0.9);
      // While the map comes closer the marks stay the same ones for a while; new ones come at rest.
      if (!laid || (rests && whole !== zoom) || Math.abs(at.zoom - whole - 0.5) > 1.3 || (far && !later)) this.group(zoom);
      else if (laid.zoom === at.zoom) {
        const [right, below] = by(laid);
        this.layer.style.transform = `translate(${right}px, ${below}px)`;
        return;
      }
      this.laid = at;
      this.layer.style.transform = "";
      for (const { button, x, y } of this.buttons.values()) {
        const by = x - at.x;
        button.style.transform = `translate(${((by - Math.round(by)) * scale + this.width / 2).toFixed(1)}px, ${((y - at.y) * scale + this.height / 2).toFixed(1)}px)`;
      }
    }

    /** Work out the marks around here; those that stay as they are keep their buttons. */
    group(zoom) {
      Object.assign(this, { around: this.at, whole: zoom });
      const buttons = new Map();
      for (const mark of this.marks.at(zoom, this.seen(AROUND))) {
        const key = `${zoom} ${mark.key} ${mark.n} ${mark.row}`;
        buttons.set(key, { ...mark, button: this.buttons.get(key)?.button || this.mark(mark) });
      }
      for (const [key, { button }] of this.buttons) if (!buttons.has(key)) button.remove();
      this.layer.append(...[...buttons.values()].map(({ button }) => button).filter((button) => !button.isConnected));
      this.buttons = buttons;
    }

    mark({ n, row, area }) {
      const said = n === 1 ? "1 photo" : `${qfoto.number(n)} photos`;
      return make("button.mark", { type: "button", "aria-label": `${said} taken here`, title: said, onclick: () => this.moved || this.photos({ field: "area", values: area }) },
        make("img", { alt: "", decoding: "async", draggable: "false", "data-src": `${this.thumbs}/small/${qfoto.address(this.store.thumbnail(row))}`, onerror: (event) => event.target.remove() }),
        n > 1 ? make("span", {}, n < 10000 ? qfoto.number(n) : `${Math.round(n / 1000)}k`) : null);
    }

    /** Ask for the pictures of a few marks. */
    picture() {
      const waiting = this.layer.querySelectorAll("img[data-src]");
      for (const img of [...waiting].slice(0, PICTURES)) {
        img.src = img.dataset.src;
        delete img.dataset.src;
      }
      if (waiting.length > PICTURES) this.move();
    }

    /** The map has stopped: its marks for this zoom, and how many photos are in it. */
    rest() {
      if (!this.drawn) return; // its size has just changed: it rests once it is drawn
      this.lay(true);
      this.move();
      if (this.drawn !== this.at && this.drawn.zoom !== this.at.zoom) this.move(true); // it was stretched
      const many = this.marks.within(this.seen());
      this.these.hidden = !many;
      this.these.textContent = many === 1 ? "Show this photo" : `Show these ${qfoto.number(many)}`;
    }

    /** What the screen shows, as `area:` has it. */
    area() {
      const { left, right, top, bottom } = this.seen();
      const around = (x) => longitude(x - Math.floor(x));
      const [west, east] = right - left >= 1 ? [-180, 180] : [around(left), around(right)];
      return [latitude(Math.min(1, bottom)), west, latitude(Math.max(0, top)), east].map((value) => Number(value.toFixed(4)));
    }

    // --- pointer and keys ---

    listen() {
      const { element, pointers } = this;
      const place = (event) => {
        const box = element.getBoundingClientRect();
        return [event.clientX - box.left, event.clientY - box.top];
      };
      element.addEventListener("pointerdown", (event) => {
        if (event.button || event.target.closest(".tools, .foot")) return;
        if (!pointers.size) this.moved = false;
        this.goal = null;
        pointers.set(event.pointerId, place(event));
      });
      element.addEventListener("pointermove", (event) => {
        const before = pointers.get(event.pointerId);
        if (!before) return;
        const here = place(event);
        if (!this.moved) {
          if (Math.hypot(here[0] - before[0], here[1] - before[1]) < 4 && pointers.size === 1) return;
          this.moved = true; // so that letting go is not a click on a mark
          for (const id of pointers.keys()) element.setPointerCapture(id);
        }
        const [other] = [...pointers].filter(([id]) => id !== event.pointerId).map(([, at]) => at);
        pointers.set(event.pointerId, here);
        if (!other) return this.pan(before[0] - here[0], before[1] - here[1], false);
        const apart = (one) => Math.hypot(one[0] - other[0], one[1] - other[1]) || 1;
        this.pan((before[0] - here[0]) / 2, (before[1] - here[1]) / 2, false);
        this.closer(Math.log2(apart(here) / apart(before)), (here[0] + other[0]) / 2, (here[1] + other[1]) / 2, false);
      });
      const up = (event) => pointers.delete(event.pointerId) && setTimeout(() => (this.moved = pointers.size > 0 && this.moved));
      element.addEventListener("pointerup", up);
      element.addEventListener("pointercancel", up);
      element.addEventListener("dblclick", (event) => event.target.closest(".tools, .foot, .mark") || this.closer(1, ...place(event)));
      element.addEventListener("wheel", (event) => {
        event.preventDefault();
        this.goal = null;
        const by = event.deltaMode === 1 ? event.deltaY * 20 : event.deltaY;
        this.closer(Math.max(-1, Math.min(1, -by / (event.ctrlKey ? 90 : 280))), ...place(event), false);
      }, { passive: false });
    }

    /** Whether the key meant something. */
    key(event) {
      const move = { ArrowLeft: [-STEP, 0], ArrowRight: [STEP, 0], ArrowUp: [0, -STEP], ArrowDown: [0, STEP] }[event.key];
      if (move) this.pan(...move);
      else if (event.key === "+" || event.key === "=") this.closer(1);
      else if (event.key === "-") this.closer(-1);
      else if (event.key === "0") this.fit(true);
      else return false;
      return true;
    }
  }

  /** A small map in the panel on the right: where one photo was taken. */
  class SmallMap {
    constructor(world, open) {
      this.element = make("button.small-map", { type: "button", title: "Show it on the map", "aria-label": "Show it on the map", onclick: () => open(this.at) }, make("span.dot"));
      this.world = world;
      this.make = () => {
        this.chart = new qfoto.Chart(world, (all) => this.draw(all));
        this.element.prepend(this.chart.element);
      };
    }
    show(latitude, longitude) {
      this.at = { x: across(longitude), y: down(latitude), zoom: TOWNS };
      this.draw(true);
    }
    draw(anew = false) {
      this.anew ||= anew;
      if (this.frame) return;
      this.frame = requestAnimationFrame(() => {
        this.frame = 0;
        const { clientWidth, clientHeight } = this.element;
        if (!clientWidth) return;
        if (!this.chart) this.make(); // the map's files are read when the first is shown
        // (which streets there are is known a moment after the first is shown)
        this.at.zoom = this.world.hasStreets(this.at.x, this.at.y) ? NEAR : TOWNS;
        if (this.anew) this.chart.draw(this.at, clientWidth, clientHeight);
        this.anew = false;
        this.chart.more();
      });
    }
  }

  Object.assign(qfoto, { MapView, SmallMap });
})(window);
