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
  const TRIES = 3; // files that cannot be played, one after another, before it stops

  class Page {
    constructor(said) {
      this.said = said;
      this.store = new qaudio.Store(said);
      this.queue = new qaudio.Queue();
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
      this.columns = new qaudio.Columns(this);
      this.withQueue = false;
      this.coming = new qaudio.Coming(this);
      this.media = qaudio.media(this);
      this.steps = 0; // pages one can go back
      this.middle = make("main.middle", { tabindex: "-1" });
      this.jumps = new qaudio.Letters();
      this.box = new qaudio.Box({
        search: (q) => this.go({ ...(this.state.view && this.state.view !== "home" && { view: this.state.view, sort: this.state.sort }), q }),
        take: (one) => this.take(one),
        picture: (one) => this.pictureOf(one),
      });
      this.notes = make("div.notes", { role: "status" });
      this.side = make("nav.side", { "aria-label": "The vault" }, make("p.vault", {}, said.title),
        make("ul", {}, qaudio.offered(said).map(([view, name]) => make("li", {}, make("a.entry", { href: this.address(view === "home" ? {} : { view }), "data-view": view }, name)))), (this.names = make("ul.lists", { "aria-label": "Playlists" })));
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
      this.setVolume(this.volume);
      setInterval(() => this.player.playing && (this.bar.update(), this.listen()), 250);
      setInterval(() => this.player.playing && this.keepPlace(), 5000);
      root.addEventListener("pagehide", () => {
        if (this.keeping) this.writeQueue();
        this.keepPlace();
      });
      qaudio.keys(this);
      if (qaudio.remember("with queue") && root.matchMedia("(min-width: 1000px)").matches) this.toggleQueue(true);
      this.update();
    }

    /** Read the vault: first everyone and the albums, which are drawn at once, then the recordings. */
    async read() {
      const { said, store } = this;
      const at = (name, mark) => `${store.base}.qaudio/page/data/${name}.js?${mark}`;
      const first = [qaudio.load(at("names", said.names)), qaudio.load(at("albums", said.albums))];
      const lists = qaudio.load(at("playlists", said.playlists));
      lists.catch(() => {});
      const listening = said.listening.map(([number, mark]) => [number, qaudio.load(at(`listening/${number}`, mark))]);
      for (const [, piece] of listening) piece.catch(() => {});
      const pieces = said.songs.map(([number, mark]) => qaudio.load(at(`songs/${number}`, mark)));
      for (const piece of pieces) piece.catch(() => {}); // (told of below, when it is its turn)
      const [names, albums] = await Promise.all(first);
      store.setNames(names);
      store.setAlbums(albums);
      this.follow();
      for (const piece of pieces) store.add(await piece);
      const place = new Map(said.songs.map(([number], k) => [number, k]));
      for (const [number, piece] of listening) store.addListening(place.get(number), await piece);
      store.finish();
      const episodes = `episodes ${said.vault}`;
      if (said.play.go_on) store.speech = new qaudio.Speech(store, qaudio.remember(episodes), (changes) => qaudio.remember(episodes, { ...qaudio.remember(episodes), ...changes }));
      this.search = new qaudio.Search(store);
      const kept = `lists ${said.vault}`;
      this.lists = this.search.lists = new qaudio.Lists(store, (await lists).lists, qaudio.remember(kept), (own) => qaudio.remember(kept, own));
      this.lists.search = this.search;
      this.lists.changed = () => this.listsChanged();
      this.showLists();
      this.box.suggestions = new qaudio.Suggestions(this.search);
      this.restore();
      this.remind();
      for (const { query } of this.lists.all) if (query?.includes("lyrics:")) this.wantsLyrics(store, query);
      this.follow(true);
      // (not by title: that takes a fifth of a second at once, and is done for whoever asks for it)
      const orders = said.columns.filter((column) => column !== "title" && qaudio.sort.read(column)).map((column) => () => qaudio.sort.sorted(store, store.order, column));
      this.search.prepare([...this.box.suggestions.work, ...orders]);
      root.dispatchEvent(new Event("qaudio ready"));
      await this.readCredits(at, place);
    }

    /** What everyone else did, players and conductors: read when all else is there. */
    async readCredits(at, place) {
      const { store, said } = this;
      for (const [number, mark] of said.credits) store.addCredits(place.get(number), await qaudio.load(at(`credits/${number}`, mark)));
      this.search.forget("with");
      const { artist, album, q, show, view, recording } = this.state;
      if (said.credits.length && !view && (artist || album || show || recording || q?.includes("with:"))) this.follow(true);
      root.dispatchEvent(new Event("qaudio everyone"));
    }

    // --- playlists ---

    /** Their names, on the left. */
    showLists() {
      this.names.replaceChildren(...this.lists.all.map(({ title }) => make("li", {}, make("a.entry", { href: this.address({ playlist: title }), title }, title))));
      this.markSide();
    }

    listsChanged() {
      this.search.forget("playlist");
      this.box.suggestions.forget("playlist");
      this.showLists();
      const { playlist, view, q } = this.state;
      if (playlist || view === "playlists" || q?.includes("playlist:")) this.follow(true);
    }

    /** After a change of the list that is shown: the same line is chosen again, or another. */
    chooseAgain(line) {
      this.blocks.find((block) => block instanceof qaudio.List)?.choose(line);
    }

    /** Ask for a title, and make one: of recordings, or of a query. */
    async makeList({ title = "New playlist", ...of }, show = false) {
      const said = await qaudio.ask({ title: of.query ? "Save as a playlist" : "New playlist", text: of.query && "It keeps itself up to date: whatever matches the search is on it.", fields: [{ name: "title", label: "Name", value: this.lists.free(title), needed: true }], button: "Save" });
      if (!said?.title) return;
      const list = this.lists.make(said.title, of);
      if (show) this.go({ playlist: list.title });
      else this.tell(`“${list.title}” is a playlist now.`);
    }

    /** Which one to add recordings to. */
    addToList(rows, at) {
      const those = this.lists.all.filter((list) => !list.query);
      const add = (list) => (this.lists.add(list, rows), this.tell(`Added to “${list.title}”.`));
      qaudio.menu([["New playlist …", () => this.makeList({ rows })], ...(those.length ? [null] : []), ...those.map((list) => [list.title, () => add(list)])], at);
    }

    // --- what is shown ---

    /** The address of a view. */
    address(state) {
      return qaudio.place.write(state);
    }

    albumAddress(store, album) {
      return this.address(store.nameOf(album));
    }

    albumLink(store, album) {
      return make("a", { href: this.albumAddress(store, album), tabindex: "-1" }, store.albums.title[album]);
    }

    commas(all) {
      return all.flatMap((one, k) => (k ? [", ", one] : [one]));
    }

    /** Names as links, with commas between them. */
    links(store, names) {
      return this.commas(names.map((name) => make("a", { href: this.address({ [store.said.centre]: store.names.name[name] }), tabindex: "-1" }, store.names.name[name])));
    }

    /** The address of what shares a value: a genre, a year. */
    asks(field, value) {
      return this.address({ q: qaudio.query.write([qaudio.query.pair(field, value)]) });
    }

    link(field, value) {
      return make("a", { href: this.asks(field, value), tabindex: "-1" }, value);
    }

    /** Back to what was shown before, but never out of the page. */
    back() {
      if (this.steps > 0) root.history.back();
    }

    /** The recordings an address asks for. */
    rows(state) {
      return state.q ? this.search.find(qaudio.query.parse(state.q)) : this.store.order;
    }

    /** Go to a view, as a link does. */
    go(state) {
      root.location.hash = this.address(state);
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
      this.box.show(state.q);
      const held = this.middle.contains(document.activeElement) && document.activeElement.dataset.hold;
      const view = qaudio.view(this, this.store, state);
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
      const { view, playlist } = this.state;
      const now = view ?? (Object.keys(this.state).length ? "" : "home");
      const list = playlist && this.lists?.named(playlist)?.title;
      for (const entry of this.side.querySelectorAll(".entry")) {
        if (entry.dataset.view ? entry.dataset.view === now : entry.textContent === list) entry.setAttribute("aria-current", "page");
        else entry.removeAttribute("aria-current");
      }
    }

    /** Something was chosen while searching: open it, or play it where it belongs. */
    take({ name, album, list, row }) {
      const { store } = this;
      if (list !== undefined) return this.go({ playlist: list });
      if (name !== undefined) return this.go({ [store.said.centre]: store.names.name[name] });
      if (album !== undefined) return this.go(store.nameOf(album));
      const rows = store.album[row] < 0 ? Uint32Array.of(row) : store.inAlbum.of(store.album[row]);
      this.play(store, rows, rows.indexOf(row), false);
    }

    pictureOf({ name, album, list, row }) {
      const { store } = this;
      if (list !== undefined) return qaudio.pictureOfList(store, this.lists, this.lists.named(list));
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
          for (const field of ["lyrics", "playlist"]) this.search.forget(field);
          this.showLists();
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
      root.document.title = playing ? [song.store.title(song.row), ...song.store.who(song.row, song.store.said.centre).slice(0, 1).map((name) => song.store.names.name[name])].join(" · ") : [this.title, this.said.title].filter(Boolean).join(" · ");
    }

    /** Say something for a few seconds. */
    tell(text) {
      const note = make("p", {}, text);
      this.notes.append(note);
      setTimeout(() => note.remove(), 6000);
    }

    // --- what plays ---

    /** What the queue holds, as `{ store, row }`. */
    song(item) {
      return item === undefined ? null : { store: this.store, row: item };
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
      return { src: store.sound(row), length: store.length[row], gain: store.gain(row, this.inAlbum(item)), from: store.speech ? store.place[row] : 0 };
    }

    /** Play these, from one of them; `shuffled`, in an order of chance. */
    play(store, rows, at, shuffled) {
      if (shuffled !== undefined || store.speech) this.queue.shuffled = Boolean(shuffled); // (for speech no button shows it)
      this.failures = 0;
      const first = this.queue.set(rows, at);
      if (first !== undefined) this.start(first);
    }

    start(item) {
      this.keepPlace();
      this.player.play(this.sound(item));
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
      this.keepQueue();
      this.update();
    }

    // --- speech ---

    /** Whether what plays, or would, is speech; and whether it can be played slower and faster. */
    get talks() {
      return Boolean((this.current?.store ?? this.store).said.play.go_on);
    }

    get speeds() {
      return Boolean((this.current?.store ?? this.store).said.play.speeds);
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
      this.heard();
    }

    /** What was heard is something else now. */
    heard() {
      this.search?.forget("heard");
      for (const block of this.blocks) block.marked?.();
      this.player.changed();
    }

    markHeard(store, rows, heard) {
      store.speech.mark(rows, heard);
      this.heard();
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
      store.playedAt(row);
      this.search.forget("played");
      const mark = store.mark(row);
      const before = qaudio.remember(`played ${this.said.vault}`) ?? [];
      qaudio.remember(`played ${this.said.vault}`, [[mark, store.last[row]], ...before.filter(([one]) => one !== mark)].slice(0, REMEMBERED));
    }

    /** What this browser remembers of that. */
    remind() {
      const kept = qaudio.remember(`played ${this.said.vault}`) ?? [];
      const { store } = this;
      const rows = store.findAll(kept.map(([mark]) => mark));
      kept.forEach(([, minute], k) => rows[k] >= 0 && store.playedAt(rows[k], minute));
    }

    // --- the queue ---

    /** Its entries or their order are others now. */
    queued() {
      this.player.changed();
      this.coming.show();
      this.keepQueue();
      this.update();
    }

    /** Put these after what plays, or at the end; when nothing is there, they begin to play. */
    addToQueue(store, rows, next) {
      if (this.queue.size) {
        this.queue[next ? "addNext" : "addLast"](rows);
        this.queued();
        const what = rows.length === 1 ? `“${store.title(rows[0])}”` : qaudio.count(rows.length, store.said.words.recording);
        this.tell(next ? `${what} next` : `${what} at the end of the queue`);
      } else this.play(store, rows);
    }

    playQueued(at) {
      this.failures = 0;
      this.start(this.queue.go(at));
    }

    moveQueued(from, to) {
      this.queue.move(from, to);
      this.queued();
    }

    unqueue(at) {
      this.queue.remove(at);
      this.queued();
    }

    clearQueue() {
      this.queue.clear();
      this.queued();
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
        ["Add to a playlist …", () => this.addToList(rows, at)],
        ...(remove ? [remove] : []),
        ...(speech ? [null] : []),
        ...(speech && one && store.place[row] ? [["From the beginning", () => (speech.anew(row), play())]] : []),
        ...(speech ? [[fresh ? "Mark as heard" : "Mark as not heard", () => this.markHeard(store, rows, fresh)]] : []),
        ...(more.length ? [null, ...more] : []),
        ...(one ? [null, [`About this ${store.said.words.recording[0]} …`, () => qaudio.details(this, store, row)], [speech ? "Show it in its show" : store.album[row] < 0 ? "Show it alone" : "Show it on its album", this.address({ recording: store.mark(row) })]] : []),
        ...(name === undefined ? [] : [[`Go to ${store.names.name[name]}`, this.address({ [store.said.centre]: store.names.name[name] })]]),
      ], at);
    }

    /** Remember what is in the queue, until the next visit: soon, as several changes often come at once. */
    keepQueue() {
      clearTimeout(this.keeping);
      this.keeping = setTimeout(() => this.writeQueue(), 300);
      this.keepPlace();
    }

    writeQueue() {
      clearTimeout(this.keeping);
      this.keeping = undefined;
      qaudio.remember(`queue ${this.said.vault}`, this.queue.keep((item) => this.store.mark(item), KEPT));
    }

    /** And the place in what plays; of speech, in every episode. */
    keepPlace() {
      const { sounding, player } = this;
      if (!sounding || !player.ready) return;
      const { store, row } = sounding;
      if (!store.speech) return qaudio.remember(`place ${this.said.vault}`, { mark: store.mark(row), time: Math.floor(player.time) });
      if (store.speech.note(row, player.time, player.length)) this.heard();
    }

    /** What was in the queue the last time, and the place in the song. Nothing plays until it is asked to. */
    restore() {
      const kept = qaudio.remember(`queue ${this.said.vault}`);
      if (!kept?.items?.length || this.queue.size) return;
      const place = qaudio.remember(`place ${this.said.vault}`);
      this.queue.restore(kept, this.store.findAll(kept.items));
      const { current } = this;
      if (!current) return;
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
      else if (this.store.whole && this.store.count) this.play(this.store, this.store.order);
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
      this.queued();
    }

    repeat() {
      this.queue.repeat = { off: "all", all: "one", one: "off" }[this.queue.repeat];
      this.queued();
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

  function sorry(message) {
    document.body.append(make("div.nothing", { role: "alert" }, make("p", {}, message), make("p", {}, "The page's data can be made again with: qaudio scan")));
  }

  async function begin() {
    try {
      const said = await qaudio.load(".qaudio/page/data/manifest.js");
      qaudio.page = new Page(said);
      await qaudio.page.read();
    } catch (error) {
      sorry(error.message);
      throw error;
    }
  }

  begin();
})(window);
