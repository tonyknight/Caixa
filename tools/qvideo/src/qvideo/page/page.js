// The page: its parts put together. What it shows is in its address: a link changes the address, and the
// page follows it, so that going back and forward work, and what plays goes on.
(function (root) {
  "use strict";
  const { qvideo } = root;
  const { make } = qvideo;
  const REMEDY = "The page's data can be made again with: qvideo scan";
  const TRIES = 3; // videos that cannot be played, one after another, before it stops
  const KEPT = 2000; // videos of the queue that are remembered until the next visit
  const STEP = 10; // seconds that an arrow key goes back or forward
  const SPEEDS = [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2];
  const LONG = 600; // seconds: a longer video goes on where it was left
  const [BEGUN, OVER] = [15, 30]; // unless that was so near its beginning, or its end
  const PLACES = 300; // videos whose place this browser remembers

  class Page {
    /** `stores`: the vaults; `title`: of the library, when there may be several; `gone`: what is to be said of those that are not there. */
    constructor({ stores, title, gone }) {
      Object.assign(this, { stores, library: title, gone });
      for (const store of stores) store.queue = new qvideo.Queue();
      this.store = title ? null : stores[0]; // the vault that is in view; none when it is all of them
      [this.now] = stores; // the one whose queue plays
      this.state = {};
      this.places = new Map(); // an address -> how far it was scrolled
      this.blocks = [];
      this.failures = 0;
      this.volume = qvideo.remember("volume") ?? 1;
      this.muted = false;
      this.player = new qvideo.Player({
        ended: () => this.over(),
        failed: (one, wanted) => this.failed(wanted),
        changed: () => this.update(),
      });
      this.screen = new qvideo.Screen(this);
      this.coming = new qvideo.Coming(this);
      this.media = qvideo.media(this);
      qvideo.keys(this);
      this.steps = 0; // pages one can go back
      this.everywhere = new qvideo.Everywhere(stores);
      this.jumps = new qvideo.Letters();
      this.box = new qvideo.Box({
        search: (q, everywhere) => this.go(everywhere ? null : this.store, { ...(this.state.view && { view: this.state.view, sort: this.state.sort }), q }),
        take: (one) => this.take(one),
        picture: (one) => this.pictureOf(one),
      });
      this.shown = make("div.shown");
      this.middle = make("main.middle", { tabindex: "-1" }, this.screen.element, this.shown);
      this.notes = make("div.notes", { role: "status" });
      this.side = this.sideOf();
      document.body.append(make("div.page", {}, this.side, make("header.bar", {}, this.box.element), this.middle, this.jumps.element, this.coming.element), this.notes);
      this.middle.addEventListener("scroll", () => this.scrolled(), { passive: true });
      new ResizeObserver(() => this.place()).observe(this.middle);
      root.addEventListener("hashchange", () => {
        const { state } = root.history;
        this.steps = state ? state.steps : this.steps + 1; // (a new page of the history has no state yet)
        if (!state) root.history.replaceState({ steps: this.steps }, "");
        this.follow();
      });
      this.steps = root.history.state?.steps ?? 0;
      if (!root.history.state) root.history.replaceState({ steps: 0 }, "");
      this.setVolume(this.volume);
      setInterval(() => this.player.playing && this.screen.update(), 250);
      setInterval(() => this.player.playing && this.keepPlace(), 5000);
      root.addEventListener("pagehide", () => (this.keepPlace(), this.changed && this.writeQueue()));
      this.update();
    }

    /** What stands on the left: the views of the vault. */
    sideOf() {
      const [store] = this.stores;
      this.labels = new Map(); // a view -> where it says how many there are
      const many = (view) => this.labels.set(view, make("span.many", { hidden: true })).get(view);
      const views = qvideo.offered(store.said).map(([view, name]) => make("li", {}, make("a.entry", { href: this.address(store, view === "home" ? {} : { view }), "data-view": view }, make("span.text", {}, name), many(view))));
      return make("nav.side", { "aria-label": "The vault" }, make("p.vault", {}, store.said.title), make("ul", {}, views));
    }

    /** Read a vault, once, when it is first looked at. */
    open(store) {
      return (store.opening ??= qvideo.read(store, {
        first: () => this.follow(true),
        whole: () => {
          this.remind(store);
          this.restore(store);
          this.count(store);
          this.follow(true);
          root.dispatchEvent(new Event("qvideo ready"));
        },
      }).catch((error) => {
        store.broken = error.message;
        this.follow(true);
        throw error;
      }));
    }

    async begin() {
      await this.open(this.store);
    }

    /** How many there are of what each view shows, on the left. */
    count(store) {
      for (const [view, many] of Object.entries(qvideo.howMany(store))) {
        const label = this.labels.get(view);
        if (label) [label.textContent, label.hidden] = [qvideo.number(many), false];
      }
    }

    // --- what is shown ---

    /** The address of a view of a vault; without a vault, of all of them. */
    address(store, state) {
      return qvideo.place.write({ ...(store?.folder && { vault: store.folder }), ...state });
    }

    /** Go to a view, as a link does; `instead`: of what is shown now, to which there is no way back then. */
    go(store, state, instead = false) {
      const address = this.address(store, state);
      if (!instead) return (root.location.hash = address);
      root.history.replaceState(root.history.state, "", address);
      return this.follow();
    }

    /** The address of what shares a value: a genre, a year. */
    asks(store, field, value) {
      return this.address(store, { q: qvideo.query.write([qvideo.query.pair(field, value)]) });
    }

    /** Something was chosen while searching: open it, or play it. */
    take({ store = this.store, name, tag, list, row }) {
      if (list !== undefined) return this.go(store, { playlist: list });
      if (name !== undefined) return this.go(store, { artist: store.names.name[name] });
      if (tag !== undefined) return this.go(store, { q: qvideo.query.write([qvideo.query.pair("tag", store.tags.name[tag])]) });
      const rows = qvideo.company(store, row);
      return this.play(store, rows, rows.indexOf(row));
    }

    link(store, state, text) {
      return make("a", { href: this.address(store, state) }, text);
    }

    artistLink(store, name) {
      return this.link(store, { artist: store.names.name[name] }, store.names.name[name]);
    }

    tagLink(store, tag) {
      return this.link(store, { q: qvideo.query.write([qvideo.query.pair("tag", store.tags.name[tag])]) }, store.tags.name[tag]);
    }

    genreLink(store, genre) {
      return make("a", { href: this.asks(store, "genre", genre) }, genre);
    }

    /** Some things with a comma between them. */
    commas(some) {
      return some.flatMap((one, k) => (k ? [", ", one] : [one]));
    }

    pictureOf({ store = this.store, name, tag, row }) {
      if (name !== undefined) return store.portrait(name, ".round-one");
      if (tag !== undefined) return qvideo.picture(store.picture(store.tags.stands.get(tag)), store.tags.name[tag]);
      return row !== undefined && qvideo.picture(store.still(row), store.title(row));
    }

    /** What an address shows. */
    view(state) {
      const { store } = this;
      if (store.broken) return { title: "", blocks: [make("div.nothing", { role: "alert" }, make("p", {}, store.broken), make("p", {}, REMEDY))] };
      return store.names ? qvideo.view(this, store, state) : this.waiting();
    }

    waiting(text = "Reading…") {
      return { title: "", blocks: [make("div.nothing", { role: "status" }, text)] };
    }

    /** The address changed. `again`: it is the same, and there is more to show. */
    follow(again = false) {
      const state = qvideo.place.read(root.location.hash);
      const address = qvideo.place.write(state);
      if (address === this.shows && !again) return;
      const top = again ? this.middle.scrollTop : (this.places.get(address) ?? 0);
      if (!again) this.places.set(this.shows, this.top ?? 0);
      if (!state.video) this.browsed = state; // where one is back to, when a video becomes small
      this.shows = address;
      this.state = state;
      this.box.show(state.q);
      this.box.suggestions = this.store ? this.store.suggestions : this.everywhere;
      const held = this.shown.contains(document.activeElement) && document.activeElement.dataset.hold;
      const view = this.view(state);
      this.blocks = view.blocks.filter((block) => block.place);
      this.watch(view.watched);
      this.shown.replaceChildren(...view.blocks.map((block) => block.element ?? block));
      this.jumps.show(view.letters); // (before anything is measured: they take some of the width)
      this.title = view.title;
      this.name();
      this.markSide();
      this.place();
      this.middle.scrollTop = top;
      this.place();
      this.top = this.middle.scrollTop;
      if (held !== false) [...this.shown.querySelectorAll("[data-hold]")].find((one) => one.dataset.hold === held)?.focus({ preventScroll: true });
    }

    /** Mark on the left what is shown. */
    markSide() {
      const { view, vault, ...asked } = this.state;
      const now = view ?? (Object.keys(asked).length ? "" : "home");
      for (const entry of this.side.querySelectorAll(".entry")) {
        if (entry.dataset.view === now) entry.setAttribute("aria-current", "page");
        else entry.removeAttribute("aria-current");
      }
    }

    /** Draw what is on the screen now: first everything is measured, then changed. */
    place() {
      for (const block of this.blocks) block.measure();
      for (const block of this.blocks) block.place();
    }

    scrolled() {
      this.top = this.middle.scrollTop;
      this.drawing ??= requestAnimationFrame(() => {
        this.drawing = undefined;
        this.place();
      });
    }

    /** The name of the window: what plays, else what is shown. */
    name() {
      const { current } = this;
      root.document.title = this.player.playing && current ? current.store.title(current.row) : [this.title, this.store?.said.title ?? this.library].filter(Boolean).join(" · ");
    }

    /** Say something for a few seconds; `more` is something to do about it, `[text, what it does]`. */
    tell(text, more) {
      const note = make("p", {}, text, more && make("button", { type: "button", onclick: () => (note.remove(), more[1]()) }, more[0]));
      this.notes.append(note);
      setTimeout(() => note.remove(), 6000);
    }

    back() {
      if (this.steps > 0) root.history.back();
    }

    /** What the Escape key does: a video that is looked at becomes small, and else it goes back. */
    leave() {
      return this.state.video ? this.shrink() : this.back();
    }

    /** Look at something else while the video goes on in the corner. */
    shrink() {
      const { vault, ...state } = this.browsed ?? {};
      this.go(this.stores.find((store) => store.folder === vault) ?? this.store, state);
    }

    /** The picture on the whole screen, or no longer. */
    full() {
      const { element, film, isFull, large } = this.screen;
      if (isFull) return document.exitFullscreen();
      if (!large) this.look();
      return element.requestFullscreen ? element.requestFullscreen().catch(() => {}) : film.webkitEnterFullscreen?.(); // (a telephone's own)
    }

    // --- what plays ---

    /** The queue of the vault that plays. Each vault has its own. */
    get queue() {
      return this.now.queue;
    }

    /** What plays, or was stopped, as `{ store, row }`. */
    get current() {
      const { current } = this.queue;
      return current === undefined ? null : { store: this.now, row: current };
    }

    isCurrent(store, row) {
      const { current } = this;
      return Boolean(current) && Boolean(this.player.item) && current.store === store && current.row === row;
    }

    /** What the player needs to know of it. */
    item({ store, row }) {
      return { src: store.film(row), length: store.length[row], gain: store.gain(row), from: store.place[row], still: store.still(row, "l") };
    }

    /** Play these, from one of them, and look at it; `shuffled`, in an order of chance. */
    play(store, rows, at, shuffled) {
      this.now = store;
      this.failures = 0;
      this.asked = true;
      if (shuffled !== undefined) this.queue.shuffled = shuffled;
      if (this.queue.set(rows, at) === undefined) return;
      this.start();
      this.look();
    }

    /** Play what the queue is at. */
    start() {
      this.keepPlace();
      const { store, row } = this.current;
      this.player.play(this.item(this.current));
      this.another();
      if (store.place[row]) this.tell(`It goes on at ${qvideo.time(store.place[row])}.`, ["From the beginning", () => this.isCurrent(store, row) && this.player.seek(0)]);
    }

    /** Another one is on: say so everywhere. */
    another() {
      this.on = this.current; // what the player has, when the queue is further already
      this.screen.show(this.current);
      this.screen.put(this.screen.large);
      for (const block of this.blocks) block.marked?.();
      this.media.said();
      this.coming.show(true);
      this.keepQueue(this.now);
      this.update();
    }

    /** The video of the address is looked at: it is large, and what plays when something else did. Without one, what plays is small. */
    watch(row) {
      const { store } = this;
      if (row !== undefined && !this.isCurrent(store, row)) {
        this.now = store;
        this.asked = true;
        const [rows, there] = [qvideo.company(store, row), this.queue.entries.findIndex(({ item }) => item === row)];
        if (there >= 0) this.queue.go(there);
        else this.queue.set(rows, rows.indexOf(row));
        this.keepPlace();
        this.player.show(this.item(this.current));
        this.on = this.current;
        this.screen.show(this.current);
        this.media.said();
        this.coming.show(true);
        this.keepQueue(store);
      }
      this.screen.put(row !== undefined);
    }

    /** Go to where what plays is large. */
    look() {
      const { current } = this;
      if (current) this.go(current.store, { video: current.store.mark(current.row) });
    }

    /** After another one was begun: where the last was looked at, this one is now. */
    onward() {
      this.asked = false;
      this.start();
      if (this.state.video) this.go(this.now, { video: this.now.mark(this.current.row) }, true);
    }

    over() {
      this.keepPlace();
      if (this.queue.next(true) !== undefined) this.onward();
    }

    next() {
      if (this.queue.next() !== undefined) this.onward();
    }

    /** Back to its beginning, or, near that, to the one before. */
    previous() {
      if (this.player.time > 3 || this.queue.at === 0) return this.player.seek(0);
      this.queue.previous();
      return this.onward();
    }

    /** Play, or pause. With nothing on, the queue goes on; without one, there is nothing to do. */
    toggle() {
      if (this.player.item) {
        this.player.toggle();
        this.keepPlace();
      } else if (this.current) this.goOn();
      else return false;
      return true;
    }

    goOn() {
      this.asked = true;
      this.failures = 0;
      this.start();
      this.look();
    }

    shuffle() {
      this.queue.shuffle();
      this.queued(this.now);
    }

    repeat() {
      this.queue.repeat = { off: "all", all: "one", one: "off" }[this.queue.repeat];
      this.queued(this.now);
    }

    step(way) {
      if (!this.player.item) return false;
      this.player.seek(this.player.time + way * STEP);
      this.screen.wake();
      return true;
    }

    setSpeed(speed) {
      this.player.setSpeed(speed);
      this.update();
    }

    /** The next slower or faster speed. */
    faster(way) {
      this.setSpeed(SPEEDS[Math.max(0, Math.min(SPEEDS.length - 1, SPEEDS.indexOf(this.player.speed) + way))]);
      this.screen.wake();
    }

    askSpeed(at) {
      qvideo.menu(SPEEDS.map((speed) => [`${speed}×`, () => this.setSpeed(speed), speed === this.player.speed]), at);
    }

    mute() {
      this.muted = !this.muted;
      if (!this.muted && !this.volume) this.volume = 0.5;
      this.player.setVolume(this.muted ? 0 : this.volume * this.volume);
      this.update();
    }

    stop() {
      this.keepPlace();
      this.on = null;
      this.player.stop();
      if (this.state.video) this.shrink();
      this.screen.put(false);
      for (const block of this.blocks) block.marked?.();
    }

    setVolume(volume) {
      this.volume = volume;
      this.muted = false;
      this.player.setVolume(volume * volume); // (as loud as it looks: the ear hears a square, more or less)
      qvideo.remember("volume", volume);
      this.update();
    }

    update() {
      if (!this.media) return;
      if (this.player.time > 0) this.failures = 0;
      this.screen.update();
      this.media.moved();
      this.name();
    }

    /** This browser cannot play it. One that was asked for says so; one that followed another is passed over. */
    failed(wanted) {
      const { store, row } = this.current;
      this.failures += 1;
      const one = `“${store.title(row)}”`;
      if (wanted && !this.asked && this.failures < TRIES && this.queue.peek() !== undefined) {
        this.tell(`${one} was passed over: this browser cannot play it.`);
        return this.over();
      }
      const path = `“${store.path(row)}”`;
      return this.screen.fails(store.browser[row] === 2 ? `${path} is not there any more, or it is damaged.` : `This browser cannot play this video, but another player on this computer can: ${path}.`);
    }

    // --- the place in a long video ---

    /** Remember where it is, when it is long; near its beginning or its end there is nothing to remember. */
    keepPlace() {
      const { on, player } = this;
      if (!on || !player.ready || player.length < LONG) return;
      const { store, row } = on;
      const second = player.time < BEGUN || player.length - player.time < OVER ? 0 : Math.floor(player.time);
      if (second === store.place[row]) return;
      store.stay(row, second, qvideo.minutes());
      const name = `places ${store.said.vault}`;
      const mark = store.mark(row);
      qvideo.remember(name, [[mark, second, qvideo.minutes()], ...(qvideo.remember(name) ?? []).filter(([one]) => one !== mark)].slice(0, PLACES));
    }

    /** What this browser remembers of that, where it is newer than what the vault says. */
    remind(store) {
      const kept = qvideo.remember(`places ${store.said.vault}`) ?? [];
      const rows = store.findAll(kept.map(([mark]) => mark));
      kept.forEach(([, second, minute], k) => rows[k] !== undefined && minute >= store.left[rows[k]] && store.stay(rows[k], second, minute));
    }

    // --- the queue ---

    /** The entries of a vault's queue or their order are others now. */
    queued(store) {
      this.coming.show();
      this.keepQueue(store);
      this.update();
    }

    /** Put these after what plays, or at the end; when nothing is there, they begin to play. While another vault is watched, they
     * wait in the queue of their own. */
    addToQueue(store, rows, next) {
      const here = store === this.now;
      if (here ? !store.queue.size : !this.queue.size) return this.play(store, rows);
      const waits = store.queue.size === 0;
      store.queue[next ? "addNext" : "addLast"](rows);
      this.queued(store);
      const what = rows.length === 1 ? `“${store.title(rows[0])}”` : qvideo.count(rows.length, store.said.words.video);
      const queue = here ? "the queue" : `the queue of ${store.said.title}`;
      return this.tell(waits ? `${what} in ${queue}` : next ? `${what} next${here ? "" : ` in ${queue}`}` : `${what} at the end of ${queue}`);
    }

    /** Play one of a queue. */
    playQueued(store, at) {
      this.now = store;
      this.failures = 0;
      store.queue.go(at);
      if (!this.player.item) return this.goOn();
      this.onward();
      this.asked = true;
      return undefined;
    }

    moveQueued(store, from, to) {
      store.queue.move(from, to);
      this.queued(store);
    }

    unqueue(store, at) {
      store.queue.remove(at);
      this.queued(store);
    }

    clearQueue(store) {
      store.queue.clear();
      this.queued(store);
    }

    toggleQueue(on = !this.withQueue) {
      this.withQueue = on;
      this.coming.element.hidden = !on;
      this.coming.show(true);
      this.update();
    }

    /** What can be done with some videos. `play`: what it is to play one of them where it stands; `more`: what else. */
    menuFor(store, rows, at, { play = () => this.play(store, rows), more = [] } = {}) {
      const [row] = rows;
      const one = rows.length === 1;
      const [name] = one ? store.who(row, "artist") : [];
      const day = one && store.byDay && store.date[row] % 100 ? store.date[row] : 0;
      qvideo.menu([
        ["Play", play],
        ...(one && store.place[row] ? [["From the beginning", () => (store.stay(row, 0, 0), play())]] : []),
        ["Play next", () => this.addToQueue(store, rows, true)],
        ["Play last", () => this.addToQueue(store, rows, false)],
        ...(more.length ? [null, ...more] : []),
        ...(one ? [null, [`About this ${store.said.words.video[0]} …`, () => qvideo.details(this, store, row)]] : []),
        ...(name === undefined ? [] : [[`Go to ${store.names.name[name]}`, this.address(store, { artist: store.names.name[name] })]]),
        ...(day ? [[`Go to ${qvideo.day(day)}`, this.address(store, { day: qvideo.dayAsText(day) })]] : []),
      ], at);
    }

    /** Remember what is in a queue, until the next visit: soon, as several changes often come at once. */
    keepQueue(store) {
      clearTimeout(this.keeping);
      this.changed = new Set([...(this.changed ?? []), store]);
      this.keeping = setTimeout(() => this.writeQueue(), 300);
    }

    writeQueue() {
      clearTimeout(this.keeping);
      for (const store of this.changed) qvideo.remember(`queue ${store.said.vault}`, store.queue.keep((item) => store.mark(item), KEPT));
      this.changed = undefined;
    }

    /** What was in the queue the last time. Nothing is on until somebody asks for it. */
    restore(store) {
      const kept = qvideo.remember(`queue ${store.said.vault}`);
      if (!kept?.items?.length || store.queue.size) return;
      store.queue.restore(kept, store.findAll(kept.items));
      this.coming.show();
      this.update();
    }
  }

  async function begin() {
    try {
      const found = await qvideo.vaults(document.documentElement.hasAttribute("data-library"));
      if (!found.stores.length) throw new Error(found.gone.join(" ") || "There is no vault here.");
      qvideo.page = new Page(found);
    } catch (error) {
      document.body.append(make("div.nothing", { role: "alert" }, make("p", {}, error.message), make("p", {}, REMEDY)));
      throw error;
    }
    await qvideo.page.begin();
  }

  begin();
})(window);
