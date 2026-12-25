// Listening to speech: every episode goes on where it was left, and what was heard is marked. A page that is
// opened from a folder can write nothing down: this browser remembers it, by the episodes' fingerprints.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const BEGUN = 10; // seconds: what was left before that begins anew
  const LAST = 60; // seconds at the end that nobody has to hear, but no more than so much of the whole:
  const PART = 0.03;

  class Speech {
    /** `kept`: what the browser remembers, `{ <mark>: [when, the place, when it was heard] }`; `keep(changes)` adds to it. */
    constructor(store, kept, keep = () => {}) {
      Object.assign(this, { store, keep });
      const marks = Object.keys(kept ?? {});
      store.findAll(marks).forEach((row, k) => {
        const [when, place, heard] = kept[marks[k]];
        if (row === undefined || when < Math.max(store.heard[row], store.left[row])) return; // (the vault knows something later)
        this.put(row, when, place, heard);
      });
    }

    put(row, when, place, heard) {
      const { store } = this;
      store.place[row] = place;
      store.left[row] = place ? when : 0;
      store.heard[row] = heard;
      if (place || heard) store.told.add("heard");
    }

    /** Set where these go on, and when they were heard. */
    set(rows, place, heard) {
      const { store } = this;
      const now = qaudio.minutes();
      const changes = {};
      for (const row of rows) {
        this.put(row, now, place, heard ?? store.heard[row]);
        changes[store.mark(row)] = [now, place, store.heard[row]];
      }
      store.sorts?.delete("heard");
      this.keep(changes);
    }

    /** One was heard up to here. Whether that was its end, for the first time. */
    note(row, time, length) {
      const { store } = this;
      const over = length > 0 && time >= length - Math.min(LAST, length * PART);
      const place = over || time < Math.min(BEGUN, length * PART) ? 0 : Math.floor(time);
      const first = over && !store.heard[row];
      if (first || place !== store.place[row]) this.set([row], place, first ? qaudio.minutes() : undefined);
      return first;
    }

    /** Mark these as heard, or as not heard. */
    mark(rows, heard) {
      this.set(rows, 0, heard ? qaudio.minutes() : 0);
    }

    /** Begin one anew the next time. */
    anew(row) {
      this.set([row], 0);
    }

    /** What is left of one that was begun, in words. */
    left(row) {
      const { place, length } = this.store;
      return place[row] ? `${qaudio.long(Math.max(60, length[row] - place[row]))} left` : "";
    }

    /** The episodes of one's show, by date. */
    show(row) {
      const { store } = this;
      const show = store.centre[row];
      return show < 0 ? [] : store.order.filter((one) => store.centre[one] === show);
    }

    /** The show's next episode. */
    next(row) {
      const all = this.show(row);
      return all[all.indexOf(row) + 1];
    }

    /** Of some episodes the one to go on with: the one that was left last, else the first after the last that was heard. */
    goOn(rows) {
      const { left, heard } = this.store;
      let begun = -1;
      let latest = -1;
      rows.forEach((row, k) => {
        if (left[row] && left[row] >= (left[rows[begun]] ?? 0)) begun = k;
        if (heard[row] && heard[row] >= (heard[rows[latest]] ?? 0)) latest = k;
      });
      if (begun >= 0 && left[rows[begun]] >= (heard[rows[latest]] ?? 0)) return begun;
      if (latest < 0) return begun;
      for (let k = 1; k < rows.length; k++) if (!heard[rows[(latest + k) % rows.length]]) return (latest + k) % rows.length;
      return begun;
    }

    /** Episodes that were begun, the latest first. */
    begun() {
      const { left, count } = this.store;
      return Array.from({ length: count }, (_, row) => row).filter((row) => left[row]).sort((a, b) => left[b] - left[a]);
    }
  }

  qaudio.Speech = Speech;
})(typeof window === "undefined" ? globalThis : window);
