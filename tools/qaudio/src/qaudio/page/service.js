// The service: with `qaudio serve`, what one does is kept in the vault. It is sent there at once, and again until the vault has it;
// until then this browser remembers it, so that nothing is lost while the service is away, or busy with an import.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const LATER = 15000; // thousandths of a second: how long a place in an episode may wait, which is another one all the time
  const AGAIN = [2, 5, 10, 30]; // seconds until it is tried again
  const START = Date.UTC(2000, 0, 1);

  /** How the page is served: "changes", when the vault keeps what is done; "read-only"; or "", from a folder. */
  const mark = root.document?.querySelector('meta[name="qaudio-served"]');
  qaudio.served = mark?.content ?? "";
  qaudio.around = !mark || "around" in mark.dataset; // (what lies around the vaults is there to be opened)

  /** A moment, as the vault writes it, from its minutes since the year 2000; without them, now. */
  const time = (minutes) => new Date(minutes === undefined ? Date.now() : START + minutes * 60000).toISOString();
  const minutesOf = (said) => Math.floor((Date.parse(said) - START) / 60000);
  const same = (one, other) => JSON.stringify(one) === JSON.stringify(other);

  class Service {
    /** `tell(text)` says something to the person; `send(address, body, last)` is `fetch`, but for tests. */
    constructor(store, tell, send = post) {
      Object.assign(this, { store, tell, post: send, failures: 0 });
      this.name = `unsent ${store.said.vault}`;
      this.unsent = { plays: [], stars: {}, places: {}, gone: [], ...qaudio.remember(this.name) };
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

    /** `changes`: of episodes, `{ <mark>: [when, the place, when it was heard] }`, in minutes. */
    places(changes) {
      for (const [mark, [when, place, heard]] of Object.entries(changes)) this.unsent.places[mark] = [time(when), place, heard ? time(heard) : null];
      this.keep(LATER);
    }

    /** A playlist of the vault is to go. */
    gone(file, mark) {
      this.unsent.gone = [...this.unsent.gone.filter(([other]) => other !== file), [file, mark]];
      this.keep(0);
    }

    keep(wait) {
      qaudio.remember(this.name, this.unsent);
      this.soon(wait);
    }

    /** Show what this browser still has, and the vault does not. */
    remind() {
      const { store, unsent } = this;
      const each = (marks, act) => store.findAll(marks).forEach((row, k) => row !== undefined && act(row, k));
      each(unsent.plays.map(([mark]) => mark), (row, k) => store.playedAt(row, minutesOf(unsent.plays[k][1]), true));
      const stars = Object.entries(unsent.stars);
      each(stars.map(([mark]) => mark), (row, k) => store.give(row, stars[k][1][1]));
    }

    /** The places that are not sent yet, as the page counts time. */
    get left() {
      return Object.fromEntries(Object.entries(this.unsent.places).map(([mark, [when, place, heard]]) => [mark, [minutesOf(when), place, heard ? minutesOf(heard) : 0]]));
    }

    get waits() {
      const { plays, stars, places, gone } = this.unsent;
      return Boolean(plays.length || gone.length || Object.keys(stars).length || Object.keys(places).length || this.store.lists?.own.length);
    }

    // --- what is answered at once ---

    /** Ask the vault for something: its answer, or an Error that says why there is none. */
    async ask(what) {
      const answer = await this.post(`${this.store.base}.qaudio/changes`, JSON.stringify(what)).catch(() => {
        throw new Error("qaudio serve does not answer.");
      });
      const said = await answer.json().catch(() => ({}));
      if (!answer.ok || !said) throw new Error(said?.wrong ?? "qaudio serve does not answer as it should.");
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
        const answer = await this.post(`${store.base}.qaudio/changes`, JSON.stringify({ mark: this.mark, ...sent, lists: lists.map(({ said }) => said) }), last);
        const said = await answer.json().catch(() => ({ wrong: "qaudio serve does not answer as it should." }));
        if (answer.ok) this.done(sent, lists, said);
        else if (answer.status === 400) this.done(sent, lists, { refused: [{ title: "", why: said.wrong }], mark: this.mark }); // it would never be taken
        else failed = said.wrong;
      } catch (error) {
        failed = "qaudio serve does not answer.";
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
      unsent.plays = unsent.plays.filter((one) => !sent.plays.some((other) => same(one, other)));
      unsent.gone = unsent.gone.filter((one) => !sent.gone.some((other) => same(one, other)));
      for (const name of ["stars", "places"]) unsent[name] = Object.fromEntries(Object.entries(unsent[name]).filter((one) => !at(name)(one)));
      qaudio.remember(this.name, unsent);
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

  qaudio.Service = Service;
})(typeof window === "undefined" ? globalThis : window);
