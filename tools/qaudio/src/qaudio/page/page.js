// The page: its parts put together. What it shows is in its address: a link changes the address, and the
// page follows it, so that going back and forward work, and the music plays on.
(function (root) {
  "use strict";
  const { qaudio } = root;
  const { make } = qaudio;
  const KEPT = 2000; // songs of the queue that are remembered until the next visit
  const REMEMBERED = 100; // songs that were played lately
  const STEPS = { music: [10, 10], speech: [15, 30] }; // seconds back and forward
  const SPEEDS = [0.75, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2];
  const REMEDY = "The page's data can be made again with: qaudio scan";
  const TRIES = 3; // files that cannot be played, one after another, before it stops

  class Page {
    /** `stores`: the vaults; `title`: of the library, when there may be several; `gone`: what is to be said of those that are not there. */
    constructor({ stores, title, gone }) {
      Object.assign(this, { stores, library: title, gone });
      for (const store of stores) store.queue = new qaudio.Queue();
      const last = (store) => qaudio.remember(`sounded ${store.said.vault}`) ?? 0;
      this.store = title ? null : stores[0]; // the vault that is in view; none when it is all of them
      this.now = stores.reduce((one, other) => (last(other) > last(one) ? other : one)); // the one that sounds, or did: its queue goes on
      this.everywhere = new qaudio.Everywhere(stores);
      this.state = {};
      this.places = new Map(); // an address -> how far it was scrolled
      this.blocks = [];
      this.failures = 0;
      this.volume = qaudio.remember("volume") ?? 1;
      this.muted = false;
      this.speed = qaudio.remember("speed") ?? 1;
      this.withColumns = Boolean(qaudio.remember("columns"));
      this.player = new qaudio.Player({
        next: () => this.sound(this.queue.peek()),
        went: () => {
          this.over();
          this.queue.next(true);
          this.shown();
        },
        ended: () => {
          this.over();
          const next = this.queue.next(true);
          if (next) this.start(next);
        },
        failed: (one, wanted) => this.failed(wanted),
        changed: () => this.update(),
      });
      this.bar = new qaudio.Bar(this);
      this.columns = new Map(); // of a vault: the three columns above its songs
      this.withQueue = false;
      this.coming = new qaudio.Coming(this);
      this.media = qaudio.media(this);
      this.steps = 0; // pages one can go back
      this.middle = make("main.middle", { tabindex: "-1" });
      this.jumps = new qaudio.Letters();
      this.box = new qaudio.Box({
        search: (q, everywhere) => this.go(everywhere ? null : this.store, { ...(this.state.view && this.state.view !== "home" && { view: this.state.view, sort: this.state.sort }), q }),
        take: (one) => this.take(one),
        picture: (one) => this.pictureOf(one),
      });
      this.notes = make("div.notes", { role: "status" });
      this.side = this.sideOf();
      document.body.append(make("div.page", {}, this.side, make("header.bar", {}, this.box.element), this.middle, this.jumps.element, this.coming.element, this.bar.element), this.notes);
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
      if (qaudio.served === "changes") qaudio.photoDrops(this);
      this.setVolume(this.volume);
      setInterval(() => this.player.playing && (this.bar.update(), this.listen()), 250);
      setInterval(() => this.player.playing && this.keepPlace(), 5000);
      root.addEventListener("pagehide", () => {
        if (this.keeping) this.writeQueue();
        this.keepPlace();
        for (const { service } of stores) if (service?.waits) service.send(true);
      });
      root.document.addEventListener("visibilitychange", () => {
        if (root.document.visibilityState === "visible") for (const { service, whole } of stores) if (whole) service?.soon(); // (what somebody put into Playlists meanwhile)
      });
      qaudio.keys(this);
      if (qaudio.remember("with queue") && root.matchMedia("(min-width: 1000px)").matches) this.toggleQueue(true);
      this.update();
    }

    /** What stands on the left: the views of the vault and its playlists; in a library so of each vault, beneath its name. */
    sideOf() {
      const lists = new Map(this.stores.map((store) => [store, make("ul.lists", { "aria-label": "Playlists" })]));
      this.names = lists;
      this.toCheck = new Map(this.stores.map((store) => [store, make("li", { hidden: true }, make("a.entry", { href: this.address(store, { view: "check" }), "data-view": "check" }))]));
      this.labels = new Map(this.stores.map((store) => [store, new Map()])); // of a vault: a view -> where it says how many there are
      const many = (store, view) => this.labels.get(store).set(view, make("span.many", { hidden: true })).get(view);
      const views = (store, all) => [...all.map(([view, name]) => make("li", {}, make("a.entry", { href: this.address(store, view === "home" ? {} : { view }), "data-view": view }, make("span.text", {}, name), many(store, view)))), ...(qaudio.served === "changes" ? [this.toCheck.get(store), make("li", {}, make("a.entry", { href: this.address(store, { view: "missing" }), "data-view": "missing" }, make("span.text", {}, "What's missing")))] : [])];
      const back = this.stores.map((store) => store.back).find(Boolean); // (beside the music, when that plays)
      const away = back && make("a.back", { href: back.link, onclick: ({ currentTarget }) => (currentTarget.target = this.player.playing ? "_blank" : "") }, back.name);
      if (!this.library) {
        const [store] = this.stores;
        return make("nav.side", { "aria-label": "The vault" }, away, make("p.vault", {}, store.said.title), make("ul", {}, views(store, qaudio.offered(store.said))), lists.get(store));
      }
      this.parts = new Map(this.stores.map((store) => [store, make("li", {}, make("a.entry.of", { href: this.address(store, {}), "data-view": "home" }, make("span.text", {}, store.folder)), make("div.within", {}, make("ul", {}, views(store, qaudio.offered(store.said).filter(([view]) => view !== "home"))), lists.get(store)))]));
      this.all = make("a.entry.of", { href: this.address(null, {}) }, make("span.text", {}, "All vaults"));
      return make("nav.side", { "aria-label": "The vaults" }, away, make("p.vault", {}, this.library), make("ul.vaults", {}, make("li", {}, this.all), [...this.parts.values()]));
    }

    /** Read a vault, once, when it is first looked at. */
    open(store) {
      const shown = () => !this.store || this.store === store;
      return (store.opening ??= qaudio.read(store, {
        first: () => shown() && this.follow(true),
        tell: (text) => this.tell(text),
        whole: () => {
          store.suggestions.beside = this.stores.length > 1; // (there are others to look in)
          this.showLists(store);
          this.count(store);
          this.restore(store);
          this.remind(store);
          for (const { query } of store.lists.all) if (query?.includes("lyrics:")) this.wantsLyrics(store, query);
          if (shown()) this.follow(true);
          root.dispatchEvent(new Event("qaudio ready"));
          if (store.service) qaudio.askWho(store, () => (this.countWho(store), this.state.view === "check" && this.store === store && this.follow(true)));
        },
        everyone: () => {
          const { artist, album, q, show, view, recording } = this.state;
          if (store.said.credits.length && shown() && !view && (artist || album || show || recording || q?.includes("with:"))) this.follow(true);
          root.dispatchEvent(new Event("qaudio everyone"));
        },
      }).catch((error) => {
        store.broken = error.message;
        if (shown()) this.follow(true);
        throw error;
      }));
    }

    /** Begin: with what is asked for; then with the vault that sounded last, whose queue is there again. */
    async begin() {
      if (this.library) this.follow();
      await this.openAll([this.store ?? this.now, ...(qaudio.remember(`sounded ${this.now.said.vault}`) ? [this.now] : [])]);
    }

    /** One after the other, so that the first is there soon. */
    async openAll(stores) {
      for (const store of stores) await this.open(store).catch((error) => console.error(error));
    }

    // --- playlists ---

    /** Their names, on the left, and how many are on each. */
    showLists(store) {
      const { lists } = store;
      const entry = (list) => {
        const many = lists.count(list);
        return make(`a.entry${list.query ? ".itself" : ""}`, { href: this.address(store, { playlist: list.title }), title: list.title, "data-list": list.title }, make("span.text", {}, list.title), many !== undefined && make("span.many", {}, qaudio.number(many)));
      };
      const names = this.names.get(store);
      names.replaceChildren(...lists.all.map((list) => make("li", {}, entry(list))), ...names.querySelectorAll(".fresh")); // (songs are on their way there)
      store.lists.changed = () => this.listsChanged(store);
      this.markSide();
    }

    /** How many there are of what each view shows, on the left. */
    count(store) {
      const some = this.labels.get(store);
      for (const [view, many] of Object.entries(qaudio.howMany(store))) {
        const label = some.get(view);
        if (label) [label.textContent, label.hidden] = [qaudio.number(many), false];
      }
    }

    /** Something is known now that a playlist may ask for, which keeps itself up to date: soon, as often several things are. */
    countLists(store) {
      clearTimeout(this.counting);
      if (store.lists?.all.some(({ query }) => query)) this.counting = setTimeout(() => this.showLists(store), 200);
    }

    /** How many wait for an answer who is meant, on the left. */
    countWho(store) {
      const [entry, many] = [this.toCheck.get(store), qaudio.waiting(store)];
      entry.hidden = !many && this.state?.view !== "check";
      entry.firstChild.replaceChildren(make("span.text", {}, "To check"), many ? make("span.many", {}, qaudio.number(many)) : "");
    }

    listsChanged(store) {
      store.search.forget("playlist");
      store.suggestions.forget("playlist");
      this.showLists(store);
      this.count(store);
      const { playlist, view, q } = this.state;
      if (playlist || view === "playlists" || q?.includes("playlist:")) this.follow(true);
    }

    /** After a change of the list that is shown: the same line is chosen again, or another. */
    chooseAgain(line) {
      this.blocks.find((block) => block instanceof qaudio.List)?.choose(line);
    }

    /** Ask for a title, and make one: of recordings, or of a query. */
    async makeList(store, { title = "New playlist", ...of }, show = false) {
      const said = await qaudio.ask({ title: of.query ? "Save as a playlist" : "New playlist", text: of.query && "It keeps itself up to date: whatever matches the search is on it.", fields: [{ name: "title", label: "Name", value: store.lists.free(title), needed: true }], button: "Save" });
      if (!said?.title) return;
      const list = store.lists.make(said.title, of);
      if (show) this.go(store, { playlist: list.title });
      else this.tell(`“${list.title}” is a playlist now.`);
    }

    /** Which one to add recordings to. */
    addToList(store, rows, at) {
      const those = store.lists.all.filter((list) => !list.query);
      const add = (list) => (store.lists.add(list, rows), this.tell(`Added to “${list.title}”.`));
      qaudio.menu([["New playlist …", () => this.makeList(store, { rows })], ...(those.length ? [null] : []), ...those.map((list) => [list.title, () => add(list)])], at);
    }

    /** Songs were let go on a playlist. What is on it already is not put there once more. */
    bring(store, list, rows) {
      const there = new Set(store.lists.rows(list));
      const some = rows.filter((row) => !there.has(row));
      const said = (all) => (all.length === 1 ? `“${store.title(all[0])}”` : qaudio.count(all.length, store.said.words.recording));
      const left = rows.length - some.length;
      if (!some.length) return this.tell(`${said(rows)} ${left === 1 ? "is" : "are"} on “${list.title}” already.`);
      store.lists.add(list, some);
      this.tell(`${said(some)} added to “${list.title}”.${left ? ` ${qaudio.number(left)} ${left === 1 ? "was" : "were"} on it already.` : ""}`);
    }

    // --- what is shown ---

    /** The address of a view of a vault; without a vault, of all of them. */
    address(store, state) {
      return qaudio.place.write({ ...(store?.folder && { vault: store.folder }), ...state });
    }

    albumAddress(store, album) {
      return this.address(store, store.nameOf(album));
    }

    albumLink(store, album) {
      return make("a", { href: this.albumAddress(store, album), tabindex: "-1" }, store.albums.title[album]);
    }

    commas(all) {
      return all.flatMap((one, k) => (k ? [", ", one] : [one]));
    }

    /** Names as links, with commas between them. */
    links(store, names) {
      return this.commas(names.map((name) => make("a", { href: this.address(store, { [store.said.centre]: store.names.name[name] }), tabindex: "-1" }, store.names.name[name])));
    }

    /** The address of what shares a value: a genre, a year. */
    asks(store, field, value) {
      return this.address(store, { q: qaudio.query.write([qaudio.query.pair(field, value)]) });
    }

    link(store, field, value) {
      return make("a", { href: this.asks(store, field, value), tabindex: "-1" }, value);
    }

    /** Back to what was shown before, but never out of the page. */
    back() {
      if (this.steps > 0) root.history.back();
    }

    /** The recordings an address asks for. */
    rows(store, state) {
      return state.q ? store.search.find(qaudio.query.parse(state.q)) : store.order;
    }

    columnsOf(store) {
      if (!this.columns.has(store)) this.columns.set(store, new qaudio.Columns(this, store));
      return this.columns.get(store);
    }

    /** Go to a view, as a link does. */
    go(store, state) {
      root.location.hash = this.address(store, state);
    }

    /** What an address shows. */
    view(state) {
      const { store } = this;
      if (!store) return state.vault ? { title: "", blocks: [make("div.nothing", {}, make("p", {}, `There is no vault “${state.vault}” here.`), make("a.button", { href: this.address(null, {}) }, "Show all vaults"))] } : qaudio.viewAll(this, state);
      if (store.broken) return { title: "", blocks: [make("div.nothing", { role: "alert" }, make("p", {}, store.broken), make("p", {}, REMEDY))] };
      return store.albums ? qaudio.view(this, store, state) : this.waiting();
    }

    /** The address changed. `again`: it is the same, and there is more to show. */
    follow(again = false) {
      const state = qaudio.place.read(root.location.hash);
      const address = qaudio.place.write(state);
      if (address === this.shows && !again) return;
      const top = again ? this.middle.scrollTop : (this.places.get(address) ?? 0);
      if (!again) this.places.set(this.shows, this.top ?? 0);
      this.shows = address;
      this.state = state;
      this.store = this.library ? (this.stores.find(({ folder }) => folder === state.vault) ?? null) : this.stores[0];
      if (!again) this.openAll(this.store ? [this.store] : this.stores);
      this.box.show(state.q);
      if (this.library) this.box.looks(this.store?.folder ?? "all vaults");
      this.box.suggestions = this.store ? this.store.suggestions : this.everywhere;
      const held = this.middle.contains(document.activeElement) && document.activeElement.dataset.hold;
      const view = this.view(state);
      this.blocks = [...view.blocks.filter((block) => block.place), ...(view.within ?? [])];
      this.middle.replaceChildren(...view.blocks.map((block) => block.element ?? block));
      this.jumps.show(view.letters); // (before anything is measured: they take some of the width)
      this.title = view.title;
      this.name();
      this.markSide();
      this.place();
      this.middle.scrollTop = top;
      this.place();
      this.top = this.middle.scrollTop;
      if (held !== false) [...this.middle.querySelectorAll("[data-hold]")].find((one) => one.dataset.hold === held)?.focus({ preventScroll: true });
      for (const block of this.blocks) if (block.first >= 0 && !top) block.choose(block.first);
    }

    /** Mark on the left what is shown. */
    markSide() {
      const { store } = this;
      const { view, playlist, vault, ...asked } = this.state;
      const now = view ?? (playlist || Object.keys(asked).length ? "" : "home");
      const list = playlist && store?.lists?.named(playlist)?.title;
      const mark = (entry, is) => (is ? entry.setAttribute("aria-current", "page") : entry.removeAttribute("aria-current"));
      if (this.library) {
        mark(this.all, !store && now === "home");
        for (const [one, part] of this.parts) part.classList.toggle("open", one === store);
      }
      for (const entry of this.side.querySelectorAll(".entry")) {
        if (entry === this.all) continue;
        const here = !this.library || this.parts.get(store)?.contains(entry);
        mark(entry, here && (entry.dataset.view ? entry.dataset.view === now : entry.dataset.list === list));
      }
    }

    /** Something was chosen while searching: open it, or play it where it belongs. */
    take({ store = this.store, name, album, list, row }) {
      if (list !== undefined) return this.go(store, { playlist: list });
      if (name !== undefined) return this.go(store, { [store.said.centre]: store.names.name[name] });
      if (album !== undefined) return this.go(store, store.nameOf(album));
      const rows = store.album[row] < 0 ? Uint32Array.of(row) : store.inAlbum.of(store.album[row]);
      this.play(store, rows, rows.indexOf(row), false);
    }

    pictureOf({ store = this.store, name, album, list, row }) {
      if (list !== undefined) return qaudio.pictureOfList(store, store.lists, store.lists.named(list));
      if (name !== undefined) return store.portrait(name, ".round-one");
      if (album !== undefined) return qaudio.picture(store.picture(store.albums.cover[album]), store.albums.title[album]);
      return row !== undefined && qaudio.picture(store.picture(store.cover(row)), store.title(row));
    }

    /** Show the columns above the songs, or not. */
    toggleColumns() {
      qaudio.remember("columns", !this.withColumns);
      this.withColumns = !this.withColumns;
      this.follow(true);
    }

    waiting(text = "Reading…") {
      return { title: "", blocks: [make("div.nothing", { role: "status" }, text)] };
    }

    /** Whether a query asks for words of songs that were not read yet. They are read then, and the page drawn again. */
    wantsLyrics(store, q) {
      if (store.lyrics || !store.said.lyrics.pieces.length || !qaudio.query.parse(q).some(({ field }) => field === "lyrics")) return false;
      qaudio.readLyrics(store).then(
        () => {
          for (const field of ["lyrics", "playlist"]) store.search.forget(field);
          this.showLists(store);
          this.follow(true);
        },
        (error) => this.tell(error.message),
      );
      return true;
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
      const song = this.current;
      const playing = song && this.player.playing;
      root.document.title = playing ? [song.store.title(song.row), ...song.store.who(song.row, song.store.said.centre).slice(0, 1).map((name) => song.store.names.name[name])].join(" · ") : [this.title, this.store?.said.title ?? this.library].filter(Boolean).join(" · ");
    }

    /** Say something for a few seconds. */
    tell(text) {
      const note = make("p", {}, text);
      this.notes.append(note);
      setTimeout(() => note.remove(), 6000);
    }

    // --- what plays ---

    /** The queue of the vault that sounds. Each vault has its own, and keeps it when another one is listened to. */
    get queue() {
      return this.now.queue;
    }

    /** What the queue holds, as `{ store, row }`. */
    song(item, store = this.now) {
      return item === undefined ? null : { store, row: item };
    }

    get current() {
      return this.song(this.queue.current);
    }

    isCurrent(store, row) {
      const song = this.current;
      return Boolean(song) && song.store === store && song.row === row;
    }

    /** Whether it plays with its album: the one before or after it is of the same. */
    inAlbum(item) {
      const { store, row } = this.song(item);
      return this.queue.beside(item).some((other) => {
        const song = this.song(other);
        return song.store === store && store.album[song.row] === store.album[row];
      });
    }

    /** What the player needs to know of it. */
    sound(item) {
      const song = this.song(item);
      if (!song) return song;
      const { store, row } = song;
      const together = this.inAlbum(item);
      const joins = together && store.album[row] >= 0 && !store.speech ? `${store.folder ?? ""}/${store.album[row]}` : null; // to the next with the same
      return { src: store.sound(row), length: store.length[row], gain: store.gain(row, together), from: store.speech ? store.place[row] : 0, joins };
    }

    /** Play these, from one of them; `shuffled`, in an order of chance. */
    play(store, rows, at, shuffled) {
      this.now = store;
      if (shuffled !== undefined || store.speech) this.queue.shuffled = Boolean(shuffled); // (for speech no button shows it)
      this.failures = 0;
      const first = this.queue.set(rows, at);
      if (first !== undefined) this.start(first);
    }

    /** `from`: the second to begin at, if not where it belongs. */
    start(item, from) {
      this.keepPlace();
      const sound = this.sound(item);
      this.player.play(from === undefined ? sound : { ...sound, from });
      this.shown();
    }

    /** Another one plays: say so everywhere. */
    shown() {
      Object.assign(this, { listened: 0, counted: false, sounding: this.current });
      this.goOn();
      this.bar.show(this.current);
      this.media.said();
      for (const block of this.blocks) block.marked?.();
      this.coming.show(true);
      this.keepQueue(this.now);
      qaudio.remember(`sounded ${this.now.said.vault}`, Date.now());
      this.update();
    }

    // --- speech ---

    /** Whether what plays, or would, is speech; and whether it can be played slower and faster. */
    get talks() {
      return Boolean(this.now.said.play.go_on);
    }

    get speeds() {
      return Boolean(this.now.said.play.speeds);
    }

    /** Another one is at hand: after the last of the queue comes the show's next episode. */
    goOn() {
      this.player.setSpeed(this.speeds ? this.speed : 1);
      const { current, queue } = this;
      if (!current?.store.speech || queue.at < queue.size - 1 || queue.repeat !== "off") return;
      const next = current.store.speech.next(current.row);
      if (next !== undefined) queue.addLast([next]);
    }

    /** What plays has come to its end. */
    over() {
      const { sounding } = this;
      if (!sounding?.store.speech) return;
      sounding.store.speech.note(sounding.row, 1, 1);
      this.heard(sounding.store);
    }

    /** What was heard is something else now. */
    heard(store) {
      store.search.forget("heard");
      this.countLists(store);
      for (const block of this.blocks) block.marked?.();
      this.player.changed();
    }

    markHeard(store, rows, heard) {
      store.speech.mark(rows, heard);
      this.heard(store);
    }

    step(way) {
      const [back, on] = STEPS[this.talks ? "speech" : "music"];
      this.player.seek(this.player.time + (way < 0 ? -back : on));
    }

    setSpeed(speed) {
      this.speed = speed;
      this.player.setSpeed(speed);
      qaudio.remember("speed", speed);
      this.update();
    }

    /** The next slower or faster speed. */
    faster(way) {
      const at = SPEEDS.indexOf(this.speed);
      this.setSpeed(SPEEDS[Math.max(0, Math.min(SPEEDS.length - 1, (at < 0 ? SPEEDS.indexOf(1) : at) + way))]);
    }

    askSpeed(at) {
      qaudio.menu(SPEEDS.map((speed) => [`${speed}×`, () => this.setSpeed(speed), speed === this.speed]), at);
    }

    /** What is heard to its half, or for four minutes, was played. From a folder a page can write nothing down: this browser
     * remembers it, for the first page. */
    listen() {
      const { current, player } = this;
      const now = performance.now() / 1000;
      if (current && !player.audio.paused) this.listened += Math.min(now - (this.looked ?? now), 5);
      this.looked = now;
      if (this.counted || !current || this.listened * player.speed < Math.min(player.length / 2, 240)) return;
      this.counted = true;
      const { store, row } = current;
      const { service } = store;
      store.playedAt(row, undefined, Boolean(service));
      store.search.forget("played");
      this.countLists(store);
      const mark = store.mark(row);
      if (service) {
        store.search.forget("plays");
        for (const block of this.blocks) block.told?.("plays");
        return service.played(mark);
      }
      const before = qaudio.remember(`played ${store.said.vault}`) ?? [];
      qaudio.remember(`played ${store.said.vault}`, [[mark, store.last[row]], ...before.filter(([one]) => one !== mark)].slice(0, REMEMBERED));
    }

    /** Give some recordings so many stars; none, for 0. */
    give(store, rows, many) {
      for (const row of rows) store.give(row, many);
      store.search.forget("stars");
      this.countLists(store);
      store.service.stars(Array.from(rows, (row) => store.mark(row)), many);
      for (const block of this.blocks) block.told?.("stars");
      this.bar.rate();
    }

    askStars(store, rows, at) {
      const now = rows.every((row) => store.stars[row] === store.stars[rows[0]]) ? store.stars[rows[0]] : -1;
      qaudio.menu([5, 4, 3, 2, 1, 0].map((many) => [many ? "★".repeat(many) : "No stars", () => this.give(store, rows, many), many === now]), at);
    }

    /** What this browser remembers of that. */
    remind(store) {
      if (store.service) return;
      const kept = qaudio.remember(`played ${store.said.vault}`) ?? [];
      const rows = store.findAll(kept.map(([mark]) => mark));
      kept.forEach(([, minute], k) => rows[k] >= 0 && store.playedAt(rows[k], minute));
    }

    // --- the queue ---

    /** The entries of a vault's queue or their order are others now. */
    queued(store) {
      if (store === this.now) this.player.changed();
      this.coming.show();
      this.keepQueue(store);
      this.update();
    }

    /** Put these after what plays, or at the end; when nothing is there, they begin to play. While another vault is
     * listened to, they wait in the queue of their own. */
    addToQueue(store, rows, next) {
      const here = store === this.now;
      if (here ? !store.queue.size : !this.queue.size) return this.play(store, rows);
      const waits = store.queue.size === 0;
      store.queue[next ? "addNext" : "addLast"](rows);
      this.queued(store);
      const what = rows.length === 1 ? `“${store.title(rows[0])}”` : qaudio.count(rows.length, store.said.words.recording);
      const queue = here ? "the queue" : `the queue of ${store.said.title}`;
      this.tell(waits ? `${what} in ${queue}` : next ? `${what} next${here ? "" : ` in ${queue}`}` : `${what} at the end of ${queue}`);
    }

    /** Play one of a queue. Back in a vault where one stopped, it goes on there. */
    playQueued(store, at) {
      const { mark, time } = (store !== this.now && at === store.queue.at && qaudio.remember(`place ${store.said.vault}`)) || {};
      this.now = store;
      this.failures = 0;
      const item = store.queue.go(at);
      this.start(item, !store.speech && mark === store.mark(item) ? time : undefined);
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
      qaudio.remember("with queue", on);
      this.coming.show(true);
      this.bar.update();
    }

    /** What can be done with some recordings. `play`: what it is to play one of them where it stands; `remove`:
     * how it goes from there. */
    menuFor(store, rows, at, { play = () => this.play(store, rows), remove, more = [] } = {}) {
      const [row] = rows;
      const one = rows.length === 1;
      const { speech } = store;
      const fresh = speech && rows.some((each) => !store.heard[each]);
      const [name] = one ? store.who(row, store.said.centre) : [];
      qaudio.menu([
        ["Play", one ? play : () => this.play(store, rows)],
        ["Play next", () => this.addToQueue(store, rows, true)],
        ["Play last", () => this.addToQueue(store, rows, false)],
        ["Add to a playlist …", () => this.addToList(store, rows, at)],
        ...(remove ? [remove] : []),
        ...(store.service ? [["Stars …", () => this.askStars(store, rows, at)]] : []),
        ...(speech ? [null] : []),
        ...(speech && one && store.place[row] ? [["From the beginning", () => (speech.anew(row), play())]] : []),
        ...(speech ? [[fresh ? "Mark as heard" : "Mark as not heard", () => this.markHeard(store, rows, fresh)]] : []),
        ...(more.length ? [null, ...more] : []),
        ...(one ? [null, [`About this ${store.said.words.recording[0]} …`, () => qaudio.details(this, store, row)], [speech ? "Show it in its show" : store.album[row] < 0 ? "Show it alone" : "Show it on its album", this.address(store, { recording: store.mark(row) })]] : []),
        ...(name === undefined ? [] : [[`Go to ${store.names.name[name]}`, this.address(store, { [store.said.centre]: store.names.name[name] })]]),
      ], at);
    }

    /** Remember what is in a queue, until the next visit: soon, as several changes often come at once. */
    keepQueue(store) {
      clearTimeout(this.keeping);
      this.changed = new Set([...(this.changed ?? []), store]);
      this.keeping = setTimeout(() => this.writeQueue(), 300);
      this.keepPlace();
    }

    writeQueue() {
      clearTimeout(this.keeping);
      this.keeping = undefined;
      for (const store of this.changed) qaudio.remember(`queue ${store.said.vault}`, store.queue.keep((item) => store.mark(item), KEPT));
      this.changed.clear();
    }

    /** And the place in what plays; of speech, in every episode. */
    keepPlace() {
      const { sounding, player } = this;
      if (!sounding || !player.ready) return;
      const { store, row } = sounding;
      if (!store.speech) return qaudio.remember(`place ${store.said.vault}`, { mark: store.mark(row), time: Math.floor(player.time) });
      if (store.speech.note(row, player.time, player.length)) this.heard(store);
    }

    /** What was in the queue the last time, and the place in the song. Nothing plays until it is asked to. */
    restore(store) {
      const kept = qaudio.remember(`queue ${store.said.vault}`);
      if (!kept?.items?.length || store.queue.size) return;
      const place = qaudio.remember(`place ${store.said.vault}`);
      store.queue.restore(kept, store.findAll(kept.items));
      const { current } = this;
      if (!current || store !== this.now) return this.coming.show();
      const sound = this.sound(this.queue.current);
      this.player.show(!current.store.speech && place?.mark === current.store.mark(current.row) ? { ...sound, from: place.time } : sound);
      this.sounding = current;
      this.goOn();
      this.bar.show(current);
      this.media.said();
      this.coming.show(true);
    }

    update() {
      if (!this.bar) return;
      if (this.player.audio.currentTime > 0) this.failures = 0;
      this.bar.update();
      this.media.moved();
      this.name();
      document.body.classList.toggle("sounding", this.player.playing);
    }

    toggle() {
      if (this.player.item) this.player.toggle();
      else if (this.current) this.start(this.queue.current);
      else {
        const store = this.store ?? this.now;
        if (store.whole && store.count) this.play(store, store.order);
      }
    }

    next() {
      const next = this.queue.next();
      if (next !== undefined) this.start(next);
    }

    /** Back to its beginning, or, near that, to the one before; of speech at once, as each keeps its place. */
    previous() {
      if ((this.player.time > 3 && !this.talks) || this.queue.at === 0) this.player.seek(0);
      else this.start(this.queue.previous());
    }

    shuffle() {
      this.queue.shuffle();
      this.queued(this.now);
    }

    repeat() {
      this.queue.repeat = { off: "all", all: "one", one: "off" }[this.queue.repeat];
      this.queued(this.now);
    }

    setVolume(volume) {
      this.volume = volume;
      this.muted = false;
      this.player.setVolume(volume * volume); // (as loud as it looks: the ear hears a square, more or less)
      qaudio.remember("volume", volume);
      this.update();
    }

    mute() {
      this.muted = !this.muted;
      if (!this.muted && !this.volume) this.volume = 0.5;
      this.player.setVolume(this.muted ? 0 : this.volume * this.volume);
      this.update();
    }

    failed(wanted) {
      const { store, row } = this.current;
      this.tell(`“${store.title(row)}” could not be played.`);
      this.failures += 1;
      const next = wanted && this.failures < TRIES ? this.queue.next(true) : undefined;
      if (next !== undefined && this.queue.repeat !== "one") this.start(next);
    }
  }

  async function begin() {
    try {
      const found = await qaudio.vaults(document.documentElement.hasAttribute("data-library"));
      if (!found.stores.length) throw new Error(found.gone.join(" ") || "There is no vault here.");
      qaudio.page = new Page(found);
    } catch (error) {
      document.body.append(make("div.nothing", { role: "alert" }, make("p", {}, error.message), make("p", {}, REMEDY)));
      throw error;
    }
    await qaudio.page.begin();
  }

  begin();
})(window);
