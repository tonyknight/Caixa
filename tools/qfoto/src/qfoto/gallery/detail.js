// One photo as large as the window: the large thumbnail at once, then the file itself. The photos
// before and after it are fetched meanwhile, so that they are there when they are asked for.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const { make } = qfoto;
  const STEP = 1.5; // of + and -
  const LARGEST = 4; // pixels of the screen for one of the photo
  const NEAR = 2; // photos made ready on either side

  class Detail {
    /** `to(row)` shows another photo, `close()` goes back to the gallery; `faces(row)` promises the
     * faces marked in a photo: each a name, or none, and its place in parts of the photo; `clip(row)`
     * promises where the clip of a Live Photo is, in the Master Folder. */
    constructor(store, { to, close, faces, clip, thumbs = ".qfoto/thumbs" }) {
      Object.assign(this, { store, to, close, faces, clip, thumbs });
      this.rows = new Uint32Array(0);
      this.place = -1;
      this.row = -1;
      this.ready = new Map(); // address -> an image that has been fetched
      this.zoom = 1; // times the size at which the whole photo fits
      this.at = { x: 0, y: 0 }; // how far it is moved from the middle
      const button = (label, text, onclick, key) => make("button.button", { type: "button", "aria-label": label, title: key ? `${label} (${key})` : label, onclick }, text);
      this.name = make("h2.name");
      this.count = make("span.which");
      this.facing = make("button.button.side", { type: "button", title: "The boxes around faces (B)", hidden: true, onclick: () => this.face(this.boxes.hidden) });
      this.moves = button("Play its clip", make("span.icon.live"), () => this.move(), "L");
      this.moves.classList.add("side");
      this.smaller = button("Smaller", "−", () => this.larger(1 / STEP), "−");
      this.bigger = button("Larger", "+", () => this.larger(STEP), "+");
      this.whole = button("The whole photo", "Fit", () => this.fit(), "0");
      this.wide = button("Full screen", "Full screen", () => this.fill(), "F");
      this.about = button("About the photo", make("span.icon.right-side"), null, "I");
      this.about.classList.add("side");
      this.before = button("The photo before", "‹", () => this.step(-1), "←");
      this.after = button("The next photo", "›", () => this.step(1), "→");
      this.before.classList.add("before");
      this.after.classList.add("after");
      this.stage = make("div.stage");
      this.boxes = make("div.faces"); // as large as the photo, and where it is
      this.note = make("p.note", { role: "status", hidden: true });
      this.element = make("section.detail", { "aria-label": "The photo", hidden: true },
        make("header.bar", {}, button("Back to the gallery", "‹ Back", () => this.close(), "Escape"), this.name, this.count, this.moves, this.facing, this.smaller, this.whole, this.bigger, this.wide, this.about),
        (this.body = make("div.body", {}, make("div.middle", {}, this.stage, make("div.over", {}, this.boxes), this.before, this.after, this.note))));
      this.face(qfoto.remember("faces") ?? true);
      new ResizeObserver(() => this.lay()).observe(this.stage);
      this.pointing();
    }

    get shown() {
      return !this.element.hidden;
    }

    /** Show the photo at a place among `rows`; `row` alone when it is not among them. */
    show(rows, row) {
      this.rows = rows;
      this.row = row;
      this.place = rows.indexOf(row);
      this.element.hidden = false;
      const { store } = this;
      const [name, video] = [store.name(row), store.video[row]];
      this.zoom = 1;
      this.at = { x: 0, y: 0 };
      this.pixels = null; // how large the file is, once it is here
      this.note.hidden = true;
      this.name.textContent = store.date[row] ? qfoto.day(store.date[row]) : "Undated";
      this.name.title = name;
      this.count.textContent = this.place < 0 ? "" : `${qfoto.number(this.place + 1)} of ${qfoto.number(rows.length)}`;
      this.before.disabled = this.place <= 0;
      this.after.disabled = this.place < 0 || this.place >= rows.length - 1;
      for (const one of [this.smaller, this.whole, this.bigger]) one.hidden = Boolean(video);
      this.moves.hidden = !store.live[row];
      this.stop();
      const label = this.label(row);
      if (video) this.video(row, label);
      else this.photo(row, label);
      this.lay();
      this.prepare();
      this.mark(row);
    }

    hide() {
      this.stop();
      this.stage.replaceChildren();
      this.element.hidden = true;
      this.row = -1;
      if (root.document.fullscreenElement) root.document.exitFullscreen();
    }

    /** A video that plays goes on in the background unless it is told not to. */
    stop() {
      this.moving(false);
      if (!this.playing) return;
      this.playing.pause();
      this.playing.removeAttribute("src");
      this.playing.load();
      this.playing = null;
    }

    // --- the faces ---

    /** A box with the name around each face the photo marks. */
    async mark(row) {
      this.boxes.replaceChildren();
      this.facing.hidden = true;
      const faces = this.store.video[row] ? [] : await this.faces(row).catch(() => []); // (the panel says what is wrong)
      if (this.row !== row || !faces.length) return;
      this.facing.textContent = `Faces (${qfoto.number(faces.length)})`;
      this.facing.hidden = false;
      this.boxes.replaceChildren(...faces.map(([name, ...place]) => {
        const box = make("div", { class: name ? null : "unnamed" }, name && make("span", {}, name));
        ["left", "top", "width", "height"].forEach((side, k) => (box.style[side] = `${place[k] * 100}%`));
        return box;
      }));
    }

    /** Show the boxes, or hide them, from now on. */
    face(shown) {
      this.boxes.hidden = !shown;
      this.facing.setAttribute("aria-pressed", String(shown));
      if (shown !== (qfoto.remember("faces") ?? true)) qfoto.remember("faces", shown);
    }

    label(row) {
      return `${this.store.video[row] ? "Video" : "Photo"}, ${qfoto.day(this.store.date[row])}, ${this.store.name(row)}`;
    }

    large(row) {
      return `${this.thumbs}/large/${qfoto.address(this.store.thumbnail(row))}`;
    }

    file(row) {
      return qfoto.address(this.store.path(row));
    }

    photo(row, label) {
      const image = this.fetch(this.large(row));
      this.draw(image, label);
      const file = this.fetch(this.file(row));
      // `decode` waits until it can be drawn at once: the thumbnail stays until then.
      file.decode().then(
        () => {
          if (this.row !== row) return;
          this.pixels = [file.naturalWidth, file.naturalHeight];
          this.draw(file, label);
          this.lay();
        },
        () => this.row === row && this.cannot(row),
      );
    }

    video(row, label) {
      const video = make("video", { controls: true, playsInline: true, preload: "metadata", poster: this.large(row), "aria-label": label });
      video.addEventListener("error", () => {
        if (this.row !== row) return;
        this.playing = null;
        this.draw(this.fetch(this.large(row)), label);
        this.lay();
        this.cannot(row);
      });
      video.addEventListener("loadedmetadata", () => {
        if (this.row !== row || !video.videoWidth) return;
        this.pixels = [video.videoWidth, video.videoHeight];
        this.lay();
      });
      video.src = this.file(row);
      this.playing = video;
      this.draw(video, label);
    }

    /** Play the clip of a Live Photo, once, in the photo's place; or stop it. */
    async move() {
      const { row } = this;
      if (this.playing) return this.still(row);
      const clip = await this.clip(row).catch(() => null); // (the panel says what is wrong)
      if (!clip || this.row !== row || this.playing) return;
      const label = `The clip of ${this.label(row)}`;
      const video = make("video", { playsInline: true, poster: this.large(row), "aria-label": label });
      video.addEventListener("ended", () => this.playing === video && this.still(row));
      video.addEventListener("error", () => {
        if (this.playing !== video) return;
        this.still(row);
        this.cannot(row, clip);
      });
      video.src = qfoto.address(clip);
      this.note.hidden = true;
      this.playing = video;
      this.moving(true);
      this.draw(video, label);
      this.fit(); // (it is seen whole)
      video.play().catch(() => {}); // (`error` says what is wrong)
    }

    /** The photo again, after its clip. */
    still(row) {
      this.stop();
      this.photo(row, this.label(row));
      this.lay();
    }

    moving(now) {
      this.moves.setAttribute("aria-pressed", String(now));
      this.element.classList.toggle("moving", now);
    }

    /** The browser has no way to show this file: the photo's own, unless another is named. */
    cannot(row, path = this.store.path(row)) {
      const type = path.split(".").pop().toUpperCase();
      this.note.replaceChildren(`This browser cannot show this ${type} file. `, make("a", { href: qfoto.address(path), target: "_blank", rel: "noopener" }, "Open the file"));
      this.note.hidden = false;
    }

    draw(what, label) {
      if (what instanceof HTMLImageElement) what.alt = label;
      what.draggable = false;
      this.shows = what;
      this.stage.replaceChildren(what);
    }

    // --- the photos before and after ---

    /** An image from this address: the one already fetched, when there is one. */
    fetch(address) {
      let image = this.ready.get(address);
      if (!image) {
        image = new Image();
        image.decoding = "async";
        image.src = address;
        this.ready.set(address, image);
      }
      return image;
    }

    prepare() {
      const { rows, place, row } = this;
      const near = [];
      if (place >= 0) for (let k = 1; k <= NEAR; k++) for (const at of [place + k, place - k]) if (at >= 0 && at < rows.length) near.push([rows[at], k]);
      const keep = new Set([this.large(row), this.file(row)]);
      for (const [other, k] of near) keep.add(this.large(other)), k === 1 && keep.add(this.file(other));
      for (const [address, image] of this.ready) {
        if (keep.has(address)) continue;
        if (!image.complete) image.src = ""; // no longer wanted: make way for what is
        this.ready.delete(address);
      }
      clearTimeout(this.preparing);
      for (const [other] of near) this.fetch(this.large(other)).decode().catch(() => {});
      // The files themselves once this one is here, or has had its time: they are a hundred times larger.
      const files = () => {
        if (this.row !== row) return;
        for (const [other, k] of near) if (k === 1 && !this.store.video[other]) this.fetch(this.file(other)).decode().catch(() => {});
      };
      const own = this.ready.get(this.file(row));
      if (own) own.decode().then(files, files);
      else this.preparing = setTimeout(files, 300);
    }

    // --- its size and place ---

    /** The size at which the whole photo fits the window. */
    get fitting() {
      const [wide, high] = [this.stage.clientWidth, this.stage.clientHeight];
      const shape = this.store.shape[this.row] || 1.5;
      let width = Math.min(wide, high * shape);
      if (this.pixels) width = Math.min(width, 2 * this.pixels[0]); // a small one is not blown up
      return [width, width / shape];
    }

    lay() {
      if (!this.shown || !this.shows) return;
      const [width, height] = this.fitting.map((side) => side * this.zoom);
      const room = [Math.max(0, (width - this.stage.clientWidth) / 2), Math.max(0, (height - this.stage.clientHeight) / 2)];
      this.at.x = Math.min(room[0], Math.max(-room[0], this.at.x));
      this.at.y = Math.min(room[1], Math.max(-room[1], this.at.y));
      for (const { style } of [this.shows, this.boxes]) {
        style.width = `${width}px`;
        style.height = `${height}px`;
        style.transform = `translate(${this.at.x - width / 2}px, ${this.at.y - height / 2}px)`;
      }
      this.stage.classList.toggle("large", room[0] + room[1] > 0);
      this.smaller.disabled = this.whole.disabled = this.zoom <= 1;
    }

    fit() {
      this.zoom = 1;
      this.lay();
    }

    /** Larger by so many times, about a point of the stage; its middle when none is given. */
    larger(times, x = 0, y = 0) {
      if (this.playing) return;
      const most = Math.max(2, (LARGEST * (this.pixels?.[0] || 4000)) / Math.max(1, this.fitting[0]) / (root.devicePixelRatio || 1));
      const zoom = Math.min(most, Math.max(1, this.zoom * times));
      const by = zoom / this.zoom;
      this.at = { x: x - (x - this.at.x) * by, y: y - (y - this.at.y) * by };
      this.zoom = zoom;
      this.lay();
    }

    /** Moving a large photo, with the pointer or the wheel; pinching; and on glass, a sweep to the next. */
    pointing() {
      const { stage } = this;
      const middle = (event) => {
        const box = stage.getBoundingClientRect();
        return [event.clientX - box.left - box.width / 2, event.clientY - box.top - box.height / 2];
      };
      let from = null;
      stage.addEventListener("pointerdown", (event) => {
        if (event.button || this.playing || !event.isPrimary) return;
        from = { x: event.clientX, y: event.clientY, at: { ...this.at }, touch: event.pointerType === "touch" };
        stage.setPointerCapture(event.pointerId);
      });
      stage.addEventListener("pointermove", (event) => {
        if (!from) return;
        this.at = { x: from.at.x + event.clientX - from.x, y: from.at.y + event.clientY - from.y };
        this.lay();
      });
      stage.addEventListener("pointerup", (event) => {
        const by = from && event.clientX - from.x;
        if (from?.touch && this.zoom === 1 && Math.abs(by) > 50) this.step(by < 0 ? 1 : -1);
        from = null;
      });
      stage.addEventListener("pointercancel", () => (from = null));
      stage.addEventListener("dblclick", (event) => {
        if (this.zoom > 1) return this.fit();
        const [x, y] = middle(event);
        this.larger(Math.max(2, (this.pixels?.[0] || 0) / this.fitting[0] / (root.devicePixelRatio || 1)), x, y); // one to one
      });
      stage.addEventListener("wheel", (event) => {
        if (this.playing) return;
        event.preventDefault();
        if (event.ctrlKey || event.metaKey) return this.larger(Math.exp(-event.deltaY / 100), ...middle(event));
        this.at = { x: this.at.x - event.deltaX, y: this.at.y - event.deltaY };
        this.lay();
      }, { passive: false });
    }

    // --- keys ---

    step(by) {
      const place = Math.min(this.rows.length - 1, Math.max(0, this.place + by));
      if (this.place >= 0 && place !== this.place) this.to(this.rows[place]);
    }

    fill() {
      if (root.document.fullscreenElement) root.document.exitFullscreen();
      else this.element.requestFullscreen?.().catch(() => {});
    }

    /** Whether the key meant something here. */
    key(event) {
      const does = {
        ArrowLeft: () => this.step(-1),
        ArrowRight: () => this.step(1),
        Home: () => this.step(-Infinity),
        End: () => this.step(Infinity),
        "+": () => this.larger(STEP),
        "=": () => this.larger(STEP),
        "-": () => this.larger(1 / STEP),
        0: () => this.fit(),
        f: () => this.fill(),
        l: () => this.moves.hidden || this.move(),
        b: () => this.facing.hidden || this.face(this.boxes.hidden),
        " ": () => this.playing && (this.playing.paused ? this.playing.play().catch(() => {}) : this.playing.pause()),
        Escape: () => this.close(),
      }[event.key.length === 1 ? event.key.toLowerCase() : event.key];
      if (!does || (event.key === " " && event.target.closest("a, button, summary"))) return false;
      does();
      return true;
    }
  }

  qfoto.Detail = Detail;
})(window);
