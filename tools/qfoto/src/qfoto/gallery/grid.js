// The photos in the middle of the page: any number of them, of which only those near the screen are
// in the page. Their small thumbnails come first; where one is drawn larger than it is, the large
// one takes its place once scrolling rests.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const GAP = 4;
  const MARGIN = 8;
  const TALLEST = 8e6; // pixels: browsers stop short of what 200,000 photos would need
  const RESTED = 90; // milliseconds without scrolling
  const FAST = 20; // screens a second, beyond which thumbnails wait until it slows
  const AWAY = -1e4;
  const AT_ONCE = 10; // thumbnails asked for in one frame; the others wait for the next

  class Grid {
    /** `said`: the manifest. `open(row)` is called when a photo is opened, `choose(row)` when one
     * is chosen, `pick()` when others are selected; without it, only one photo can be. */
    constructor(host, store, said, { open = () => {}, choose = () => {}, pick = null, thumbs = ".qfoto/thumbs" } = {}) {
      Object.assign(this, { store, said, open, choose, pick, thumbs });
      this.rows = new Uint32Array(0);
      this.height = 200;
      this.chosen = -1; // a place in `rows`
      this.picked = new Set(); // rows: several photos selected, to do something with
      this.stretch = null; // the first and last place of those Shift selected
      this.drawn = new Map(); // place -> its element
      this.spare = [];
      this.wanted = []; // photos whose thumbnails are still to be asked for
      this.top = 0; // where the page is scrolled to
      this.high = 0; // how high the screen is
      this.offset = 0; // how far the page is from where the photos are, when there are too many
      this.last = { y: 0, at: 0, speed: 0 };
      this.photos = qfoto.make("div.photos");
      this.scroller = qfoto.make("div.grid", { role: "region", "aria-label": "Photos", tabindex: "-1" }, this.photos);
      this.when = qfoto.make("div.when", { "aria-hidden": "true" });
      host.append(this.scroller, this.when);
      this.scroller.addEventListener("scroll", () => this.scrolled(), { passive: true });
      for (const kind of ["click", "dblclick"]) this.photos.addEventListener(kind, (event) => this.clicked(event));
      new ResizeObserver(() => this.resized()).observe(this.scroller);
      this.lay();
    }

    /** Show these photos. The place on the page is kept when `keep` and the photo is still there. */
    show(rows, keep = false) {
      this.look();
      const row = keep ? this.rows[this.middle()] : -1;
      const chosen = this.chosen >= 0 ? this.rows[this.chosen] : -1;
      this.rows = rows;
      this.chosen = chosen >= 0 ? rows.indexOf(chosen) : -1;
      if (this.picked.size) this.select(keep ? rows.filter((row) => this.picked.has(row)) : []);
      this.lay();
      const place = row >= 0 ? rows.indexOf(row) : -1;
      this.clear();
      // What can be seen first, and in the next frame what is above and below it.
      this.first = true;
      this.scrollTo(place >= 0 ? this.layout.top[qfoto.lineOf(this.layout, place)] - this.high / 3 : 0);
      this.first = false;
      requestAnimationFrame(() => requestAnimationFrame(() => this.draw()));
    }

    /** Draw photos about this high. */
    size(height) {
      if (height === this.height) return;
      this.height = height;
      this.again();
    }

    resized() {
      const { clientWidth: wide, clientHeight: high } = this.scroller;
      if (wide && wide !== this.wide) this.again();
      else if (high !== this.high) this.look(), this.draw();
    }

    /** Lay the same photos out again, and keep what is in the middle of the screen there. */
    again() {
      this.look();
      const place = this.middle();
      const within = place >= 0 ? this.layout.top[qfoto.lineOf(this.layout, place)] - this.y : 0;
      this.lay();
      this.clear();
      if (place >= 0) this.scrollTo(this.layout.top[qfoto.lineOf(this.layout, place)] - within);
      else this.draw();
    }

    /** The place of the photo nearest the middle of the screen; the first at the top; -1 for none. */
    middle() {
      if (!this.rows.length) return -1;
      if (this.y < 1) return 0;
      const line = qfoto.lineAt(this.layout, this.y + this.high / 2);
      return this.layout.first[line];
    }

    lay() {
      this.wide = this.scroller.clientWidth;
      this.layout = qfoto.layout(this.rows, this.store.shape, Math.max(80, this.wide - 2 * MARGIN), this.height, GAP);
      this.tall = Math.min(this.layout.total, TALLEST);
      this.photos.style.height = `${this.tall}px`;
      this.offset = 0;
    }

    clear() {
      for (const [place, photo] of this.drawn) this.drop(place, photo);
    }

    // Where the screen is among the photos. When they would make the page taller than a browser
    // allows, the page is shorter than they are: `offset` is the difference at this moment. It stays
    // the same while scrolling, so that movement is true, and is set afresh by a jump.

    get y() {
      return this.top + this.offset;
    }

    /** Note where the page is. Asking the browser is slow once something in the page has changed, so
     * it is asked once, before anything is. */
    look() {
      this.top = this.scroller.scrollTop;
      this.high = this.scroller.clientHeight;
    }

    scrollTo(y) {
      const most = Math.max(0, this.layout.total + 2 * MARGIN - this.high);
      y = Math.min(most, Math.max(0, y));
      const lost = this.layout.total - this.tall;
      this.offset = lost ? Math.round((y / Math.max(1, most)) * lost) : 0;
      this.scroller.scrollTop = y - this.offset;
      this.look();
      this.last = { y: this.y, at: performance.now(), speed: 0 };
      this.draw();
    }

    scrolled() {
      if (this.waiting) return;
      this.waiting = requestAnimationFrame((now) => {
        this.waiting = 0;
        this.look();
        const lost = this.layout.total - this.tall;
        const { high } = this;
        if (lost) {
          const { top } = this;
          const most = this.tall + 2 * MARGIN - high;
          const jumped = Math.abs(top + this.offset - this.last.y) > 2 * high;
          if (jumped || top <= 0 || top >= most - 1) {
            const y = (top / Math.max(1, most)) * (this.layout.total + 2 * MARGIN - high);
            this.offset = Math.round(y - top);
          } else if ((top < high && this.offset > 0) || (top > most - high && this.offset < lost)) {
            return this.scrollTo(this.y); // near an end of the page but not of the photos
          }
        }
        const y = this.y;
        const passed = Math.max(1, now - this.last.at);
        const moved = y - this.last.y;
        this.last = { y, at: now, speed: (Math.abs(moved) / high / passed) * 1000, down: moved >= 0 };
        this.draw();
        this.say(y);
      });
    }

    /** Put in the page what is near the screen, and take out what is not. */
    draw() {
      clearTimeout(this.resting);
      const { layout, rows } = this;
      if (!layout.lines) return;
      const y = this.y - MARGIN;
      const fast = this.last.speed > FAST;
      const [above, below] = fast || this.first ? [0.1, 0.1] : this.last.down === false ? [1.25, 0.5] : [0.5, 1.25]; // screens
      const from = layout.first[qfoto.lineAt(layout, y - this.high * above)];
      const to = layout.first[qfoto.lineAt(layout, y + this.high * (1 + below)) + 1];
      for (const [place, photo] of this.drawn) if (place < from || place >= to) this.drop(place, photo);
      const wanted = [];
      let line = qfoto.lineOf(layout, from);
      let x = 0;
      for (let place = from; place < to; place++) {
        if (place >= layout.first[line + 1]) (line += 1), (x = 0);
        const high = layout.high[line];
        const wide = qfoto.proportion(this.store.shape[rows[place]]) * high;
        let photo = this.drawn.get(place);
        if (!photo) {
          photo = this.photo(place, wide, high);
          this.drawn.set(place, photo);
        }
        const top = layout.top[line] - this.offset;
        if (photo.top !== top) {
          photo.top = top;
          photo.style.transform = `translate(${x}px, ${top}px)`;
        }
        if (!photo.asked) wanted.push(photo);
        x += wide + GAP;
      }
      this.wanted = fast ? [] : wanted;
      this.askFor();
      while (this.spare.length > this.drawn.size) this.spare.pop().remove();
      if (this.refocus && this.drawn.has(this.chosen)) {
        this.refocus = false;
        if (root.document.activeElement === this.scroller) this.focus();
      }
      this.resting = setTimeout(() => this.rest(), RESTED);
    }

    /** Ask for the thumbnails wanted, those on the screen first, a few in each frame. */
    askFor() {
      const middle = this.y - this.offset + this.high / 2;
      this.wanted = this.wanted.filter((photo) => !photo.asked && photo.top !== AWAY);
      this.wanted.sort((a, b) => Math.abs(b.top - middle) - Math.abs(a.top - middle));
      for (const photo of this.wanted.splice(-AT_ONCE)) this.ask(photo);
      if (this.wanted.length && !this.asking) {
        this.asking = requestAnimationFrame(() => ((this.asking = 0), this.askFor()));
      }
    }

    photo(place, wide, high) {
      const { store } = this;
      const row = this.rows[place];
      const photo = this.spare.pop() || this.blank();
      photo.row = row;
      photo.place = place;
      photo.top = NaN;
      photo.asked = false;
      photo.high = high;
      photo.needs = Math.max(wide, high) * (root.devicePixelRatio || 1);
      photo.style.width = `${wide}px`;
      photo.style.height = `${high}px`;
      photo.className = store.video[row] ? "photo video" : store.live[row] ? "photo live" : "photo";
      if (place === this.chosen) photo.classList.add("chosen");
      if (this.picked.has(row)) photo.classList.add("picked");
      photo.tabIndex = place === this.chosen ? 0 : -1;
      photo.href = `#photo=${store.mark(row)}`;
      photo.setAttribute("aria-label", this.label(row));
      photo.removeAttribute("aria-hidden");
      if (!photo.parentNode) this.photos.append(photo);
      return photo;
    }

    blank() {
      const image = qfoto.make("img", { alt: "", decoding: "async", draggable: "false" });
      const photo = qfoto.make("a", { id: `photo-${(this.made = (this.made ?? 0) + 1)}` }, image);
      photo.image = image;
      image.onload = () => photo.classList.add("here"); // (until then its place is plain)
      image.onerror = () => {
        if (!photo.asked) return;
        photo.classList.add("none");
        photo.dataset.type = this.store.name(photo.row).split(".").pop().toUpperCase();
      };
      return photo;
    }

    drop(place, photo) {
      this.drawn.delete(place);
      photo.asked = false;
      photo.larger = null;
      photo.image.removeAttribute("src");
      photo.top = AWAY; // out of sight, to be used again: quicker than taking it out of the page
      if (root.document.activeElement === photo) {
        // It will be another photo. The chosen one has the focus again once it is drawn.
        this.scroller.focus({ preventScroll: true });
        this.refocus = true;
      }
      photo.tabIndex = -1;
      photo.setAttribute("aria-hidden", "true");
      photo.style.transform = `translate(0, ${AWAY}px)`;
      this.spare.push(photo);
    }

    thumbnail(row, size) {
      return `${this.thumbs}/${size}/${qfoto.address(this.store.thumbnail(row))}`;
    }

    ask(photo) {
      photo.asked = true;
      photo.image.src = this.thumbnail(photo.row, "small");
    }

    /** Scrolling has paused: fetch what was passed over, and the large thumbnails that are needed. */
    rest() {
      this.last.speed = 0;
      this.when.classList.remove("shown");
      this.wanted = [...this.drawn.values()];
      // In the page the photos are in no order, as each element is used again. A screen reader has them
      // in the order they are seen.
      const inOrder = [...this.drawn.keys()].sort((a, b) => a - b).map((place) => this.drawn.get(place).id);
      this.photos.setAttribute("aria-owns", inOrder.join(" "));
      this.reachable();
      this.askFor();
      const enough = this.said.small * 1.2;
      const onScreen = (photo) => {
        const top = photo.top - this.top;
        return top < this.high && top + photo.high > 0;
      };
      const soft = [...this.drawn.values()].filter((p) => p.needs > enough && !p.larger && onScreen(p));
      const rested = this.resting;
      const next = async () => {
        // Two at a time, and none once the page moves again: drawing them would hold it up.
        const photo = soft.shift();
        if (!photo || this.resting !== rested) return;
        const larger = (photo.larger = new Image());
        larger.src = this.thumbnail(photo.row, "large");
        try {
          await larger.decode();
          if (photo.larger === larger) photo.image.src = larger.src;
        } catch (error) {
          // The small one stays.
        }
        next();
      };
      next();
      next();
    }

    /** While scrolling, say which month is on the screen. */
    say(y) {
      const line = qfoto.lineAt(this.layout, y + this.high / 3);
      this.when.textContent = qfoto.month(this.store.date[this.rows[this.layout.first[line]]]);
      this.when.classList.add("shown");
    }

    label(row) {
      const day = qfoto.day(this.store.date[row]);
      return `${this.store.video[row] ? "Video" : "Photo"}, ${day}, ${this.store.name(row)}${this.store.live[row] ? ", with a clip" : ""}${this.picked.has(row) ? ", selected" : ""}`;
    }

    // --- choosing one ---

    /** A click chooses a photo, two open it. On glass, where there is no pointer, one opens it. */
    clicked(event) {
      const photo = event.target.closest(".photo");
      if (!photo) return;
      if (event.metaKey || event.ctrlKey || event.shiftKey) {
        if (!this.pick || event.type !== "click") return; // the browser's own: a new tab or window
        event.preventDefault();
        return event.shiftKey ? this.reach(photo.place) : this.turn(photo.place);
      }
      event.preventDefault();
      this.take(photo.place);
      if (event.type === "dblclick" || event.pointerType === "touch") this.open(photo.row);
    }

    /** Mark the photo at a place as the chosen one. */
    mark(place) {
      this.drawn.get(this.chosen)?.classList.remove("chosen");
      this.chosen = place;
      this.drawn.get(place)?.classList.add("chosen");
      this.reachable();
    }

    /** Tab leads to one photo, and the arrows from there: the chosen one, or where that is not in the
     * page, the first that is seen whole. */
    reachable() {
      const { layout, drawn } = this;
      if (!drawn.size) return;
      let line = qfoto.lineAt(layout, this.y);
      if (layout.top[line] < this.y - MARGIN && line + 1 < layout.lines) line += 1;
      const at = drawn.has(this.chosen) ? this.chosen : layout.first[line];
      for (const [place, photo] of drawn) photo.tabIndex = place === at ? 0 : -1;
    }

    // --- selecting several ---

    /** Select these, and no others. */
    select(rows) {
      this.picked = new Set(rows);
      this.stretch = null;
      this.redraw();
    }

    redraw() {
      for (const photo of this.drawn.values()) {
        photo.classList.toggle("picked", this.picked.has(photo.row));
        photo.setAttribute("aria-label", this.label(photo.row));
      }
      this.photos.classList.toggle("several", this.picked.size > 0);
      this.pick();
    }

    /** Add the photo at a place, or take it away. The one that was chosen before is the first. */
    turn(place) {
      const { rows, picked, chosen } = this;
      if (!picked.size && chosen >= 0 && chosen !== place) picked.add(rows[chosen]);
      if (!picked.delete(rows[place])) picked.add(rows[place]);
      this.stretch = null;
      this.go(place);
      this.redraw();
    }

    /** Select all from the photo last chosen up to a place. */
    reach(place) {
      const { rows, picked } = this;
      const from = this.stretch ? this.stretch[0] : Math.max(0, this.chosen);
      const each = (to, what) => {
        for (let k = Math.min(from, to); k <= Math.max(from, to); k++) what(rows[k]);
      };
      if (this.stretch) each(this.stretch[1], (row) => picked.delete(row));
      each(place, (row) => picked.add(row));
      this.stretch = [from, place];
      this.go(place);
      this.redraw();
    }

    /** Choose the photo at a place, and it alone, and tell. */
    take(place, focus = true) {
      if (this.picked.size) this.select([]);
      this.go(place, focus);
    }

    go(place, focus = true) {
      this.mark(place);
      this.reveal(place);
      if (focus) this.focus();
      this.choose(this.rows[place]);
    }

    /** Choose this photo, chosen elsewhere: it is brought on the screen. */
    set(row) {
      this.look();
      const place = this.rows.indexOf(row);
      this.mark(place);
      if (place >= 0) this.reveal(place);
    }

    /** Scroll no further than is needed to see the photo at a place. */
    reveal(place) {
      const { layout } = this;
      const line = qfoto.lineOf(layout, place);
      const [top, bottom] = [layout.top[line], layout.top[line] + layout.high[line] + 2 * MARGIN];
      if (top >= this.y && bottom <= this.y + this.high) return;
      const far = bottom < this.y || top > this.y + this.high;
      this.scrollTo(far ? (top + bottom - this.high) / 2 : top < this.y ? top : bottom - this.high);
    }

    focus() {
      (this.drawn.get(this.chosen) || this.scroller).focus({ preventScroll: true });
    }

    /** Whether the key meant something here. */
    key(event) {
      const { rows, layout, chosen } = this;
      if (!rows.length) return false;
      if (this.pick && event.key.toLowerCase() === "x") return chosen >= 0 && (this.turn(chosen), true);
      if (event.key === "Escape" && this.picked.size) return this.select([]), true;
      if (event.key === "Enter" || event.key === " ") return chosen >= 0 && (this.open(rows[chosen]), true);
      const screen = (by) => {
        const y = this.y + by * (this.high - 60);
        return layout.first[qfoto.lineAt(layout, Math.max(0, y + this.high / 3))];
      };
      const to = {
        ArrowLeft: () => chosen - 1,
        ArrowRight: () => chosen + 1,
        ArrowUp: () => this.beside(-1),
        ArrowDown: () => this.beside(1),
        PageUp: () => screen(-1),
        PageDown: () => screen(1),
        Home: () => 0,
        End: () => rows.length - 1,
      }[event.key];
      if (!to) return false;
      this.look();
      const place = Math.min(rows.length - 1, Math.max(0, chosen < 0 && event.key.startsWith("Arrow") ? this.middle() : to()));
      this.pick && event.shiftKey && chosen >= 0 ? this.reach(place) : this.take(place);
      return true;
    }

    /** The photo above or below the chosen one: the one nearest its middle. */
    beside(by) {
      const { layout, rows, chosen } = this;
      const line = qfoto.lineOf(layout, chosen);
      const other = line + by;
      if (other < 0 || other >= layout.lines) return chosen;
      const wide = (place, line) => qfoto.proportion(this.store.shape[rows[place]]) * layout.high[line] + GAP;
      let middle = wide(chosen, line) / 2;
      for (let place = layout.first[line]; place < chosen; place++) middle += wide(place, line);
      let place = layout.first[other];
      for (let x = 0; place < layout.first[other + 1] - 1; place++) if ((x += wide(place, other)) > middle) break;
      return place;
    }
  }

  qfoto.Grid = Grid;
})(typeof window === "undefined" ? globalThis : window);
