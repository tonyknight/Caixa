// The service: with `qvideo serve`, what one does is kept in the vault. It is sent there at once, and again until the vault has it;
// until then this browser remembers it, so that nothing is lost while the service is away, or busy with an import.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const LATER = 15000; // thousandths of a second: how long a place in a video may wait, which is another one all the time
  const AGAIN = [2, 5, 10, 30]; // seconds until it is tried again
  const START = Date.UTC(2000, 0, 1);

  /** How the page is served: "changes", when the vault keeps what is done; "read-only"; or "", from a folder. */
  const mark = root.document?.querySelector('meta[name="qvideo-served"]');
  qvideo.served = mark?.content ?? "";
  qvideo.around = !mark || "around" in mark.dataset; // (what lies around the vaults is there to be opened)

  /** A moment, as the vault writes it, from its minutes since the year 2000; without them, now. */
  const time = (minutes) => new Date(minutes === undefined ? Date.now() : START + minutes * 60000).toISOString();
  const minutesOf = (said) => Math.floor((Date.parse(said) - START) / 60000);
  const same = (one, other) => JSON.stringify(one) === JSON.stringify(other);

  /** Ask a vault for something: its answer, or an Error that says why there is none. */
  qvideo.askVault = async (store, what, send = post) => {
    const answer = await send(`${store.base}.qvideo/changes`, JSON.stringify(what)).catch(() => {
      throw new Error("qvideo serve does not answer.");
    });
    const said = await answer.json().catch(() => null);
    if (!answer.ok || !said) throw new Error(said?.wrong ?? "qvideo serve does not answer as it should.");
    return said;
  };

  class Service {
    /** `tell(text)` says something to the person; `send(address, body, last)` is `fetch`, but for tests. */
    constructor(store, tell, send = post) {
      Object.assign(this, { store, tell, post: send, failures: 0 });
      this.name = `unsent ${store.said.vault}`;
      this.unsent = { plays: [], stars: {}, places: {}, tags: [], gone: [], ...qvideo.remember(this.name) };
      this.mark = store.said.playlists; // of the playlists the page has
    }

    // --- what is to be kept ---

    played(mark) {
      this.unsent.plays.push([mark, time()]);
      this.keep(0);
    }

    stars(marks, many) {
      for (const mark of marks) this.unsent.stars[mark] = [time(), many];
      this.keep(0);
    }

    /** A video is to go on at this second; 0: it came to its end. */
    place(mark, second) {
      this.unsent.places[mark] = [time(), second];
      this.keep(LATER);
    }

    /** Who or what a tag is: one of the `people`, one of the `subjects`, or `none`; `same`: the name of the other one that it is. */
    tag(name, part, same) {
      this.unsent.tags.push([name, part, same]);
      this.keep(0);
    }

    /** A playlist of the vault is to go. */
    gone(file, mark) {
      this.unsent.gone = [...this.unsent.gone.filter(([other]) => other !== file), [file, mark]];
      this.keep(0);
    }

    keep(wait) {
      qvideo.remember(this.name, this.unsent);
      this.soon(wait);
    }

    /** Show what this browser still has, and the vault does not. */
    remind() {
      const { store, unsent } = this;
      const each = (marks, act) => store.findAll(marks).forEach((row, k) => row !== undefined && act(row, k));
      each(unsent.plays.map(([mark]) => mark), (row, k) => store.playedAt(row, minutesOf(unsent.plays[k][1]), true));
      const stars = Object.entries(unsent.stars);
      each(stars.map(([mark]) => mark), (row, k) => store.give(row, stars[k][1][1]));
      const places = Object.entries(unsent.places);
      each(places.map(([mark]) => mark), (row, k) => store.stay(row, places[k][1][1], minutesOf(places[k][1][0])));
      for (const [name, part, same] of unsent.tags) {
        const [tag, other] = [store.tagNamed(name), same === null ? undefined : store.tagNamed(same)];
        if (tag >= 0 && other !== tag && !(other < 0)) store.answered(tag, part, other);
      }
    }

    get waits() {
      const { plays, stars, places, tags, gone } = this.unsent;
      return Boolean(plays.length || tags.length || gone.length || Object.keys(stars).length || Object.keys(places).length || this.store.lists?.own.length);
    }

    // --- what is answered at once ---

    /** Ask the vault for something: its answer, or an Error that says why there is none. */
    async ask(what) {
      const said = await qvideo.askVault(this.store, what, this.post);
      if (said.about) this.store.setAbout(said.about);
      return said;
    }

    // --- sending ---

    /** Send what there is, in so many thousandths of a second; sooner, if that was said before. */
    soon(wait = 0) {
      if (this.sending) return void (this.more = Math.min(wait, this.more ?? Infinity));
      const at = Date.now() + wait;
      if (this.timer !== undefined && this.at <= at) return;
      clearTimeout(this.timer);
      this.at = at;
      this.timer = setTimeout(() => this.send(), wait);
    }

    /** Send it now; `last`: the page is about to go. What is new in the vault comes back. */
    async send(last = false) {
      if (this.sending && !last) return;
      clearTimeout(this.timer);
      this.timer = undefined;
      const { store } = this;
      const sent = structuredClone(this.unsent);
      const lists = store.lists?.unsent() ?? [];
      this.sending = true;
      let failed;
      try {
        const answer = await this.post(`${store.base}.qvideo/changes`, JSON.stringify({ mark: this.mark, ...sent, lists: lists.map(({ said }) => said) }), last);
        const said = await answer.json().catch(() => ({ wrong: "qvideo serve does not answer as it should." }));
        if (answer.ok) this.done(sent, lists, said);
        else if (answer.status === 400) this.done(sent, lists, { refused: [{ title: "", why: said.wrong }], mark: this.mark }); // it would never be taken
        else failed = said.wrong;
      } catch (error) {
        failed = "qvideo serve does not answer.";
      }
      this.sending = false;
      const more = this.more;
      this.more = undefined;
      if (failed) return this.failed(failed);
      this.failures = 0;
      if (more !== undefined) this.soon(more);
    }

    done(sent, lists, { mark, refused = [], lists: there }) {
      const { unsent, store } = this;
      const at = (name) => ([mark, one]) => same(sent[name][mark], one); // (it may be another one by now)
      for (const name of ["plays", "tags", "gone"]) unsent[name] = unsent[name].filter((one) => !sent[name].some((other) => same(one, other)));
      for (const name of ["stars", "places"]) unsent[name] = Object.fromEntries(Object.entries(unsent[name]).filter((one) => !at(name)(one)));
      qvideo.remember(this.name, unsent);
      this.mark = mark;
      if (there || lists.length) store.lists?.kept(there, lists, refused);
      for (const { why } of refused) this.tell(why);
    }

    failed(why) {
      if (this.failures === 1) this.tell(`${why} What you do is remembered here, and kept in the vault as soon as it can be.`); // (once is nothing)
      this.soon(AGAIN[Math.min(this.failures++, AGAIN.length - 1)] * 1000);
    }
  }

  function post(address, body, last) {
    return root.fetch(address, { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: last && body.length < 60000 });
  }

  qvideo.Service = Service;
})(typeof window === "undefined" ? globalThis : window);
