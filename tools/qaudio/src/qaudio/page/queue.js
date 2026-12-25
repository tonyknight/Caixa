// What plays, and what comes after it. The queue is a list and a place in it; it knows nothing of
// sound or of the page. What stands in it are items: whatever was put in.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});

  class Queue {
    /** `chance` gives a number from 0 to 1, as `Math.random` does. */
    constructor(chance = Math.random) {
      this.chance = chance;
      this.entries = []; // `{ item, n }`: `n` is its place before everything was shuffled
      this.at = -1;
      this.shuffled = false;
      this.repeat = "off"; // or `all`, or `one`
    }

    get current() {
      return this.entries[this.at]?.item;
    }

    get size() {
      return this.entries.length;
    }

    /** Begin anew with these, at one of them; without a place, at the first, or shuffled at any. */
    set(items, at) {
      this.entries = Array.from(items, (item, n) => ({ item, n }));
      this.at = this.entries.length ? (at ?? (this.shuffled ? Math.floor(this.chance() * this.entries.length) : 0)) : -1;
      if (this.shuffled) this.mix();
      return this.current;
    }

    /** Put what is still to come in an order of chance: everything plays once before anything again. */
    mix() {
      const { entries, at } = this;
      if (at < 0) return;
      const [first] = entries.splice(at, 1);
      for (let k = entries.length - 1; k > 0; k--) {
        const other = Math.floor(this.chance() * (k + 1));
        [entries[k], entries[other]] = [entries[other], entries[k]];
      }
      entries.unshift(first);
      this.at = 0;
    }

    shuffle(on = !this.shuffled) {
      if (on === this.shuffled) return;
      this.shuffled = on;
      if (on) this.mix();
      else {
        const now = this.entries[this.at];
        this.entries.sort((a, b) => a.n - b.n);
        this.at = this.entries.indexOf(now);
      }
    }

    /** What plays when the current one has ended; undefined when that was the last. */
    peek() {
      if (this.repeat === "one") return this.current;
      return this.entries[this.at + 1]?.item ?? (this.repeat === "all" && !this.shuffled ? this.entries[0]?.item : undefined);
    }

    /** What stands before and after an item that is played now or next, when it is played in its order. */
    beside(item) {
      if (this.shuffled) return [];
      const at = [this.at, this.at + 1, 0].find((place) => this.entries[place]?.item === item);
      return at === undefined ? [] : [this.entries[at - 1], this.entries[at + 1]].filter(Boolean).map((one) => one.item);
    }

    /** Go on. `ended`: the current one came to its end, rather than being passed over. */
    next(ended = false) {
      if (ended && this.repeat === "one") return this.current;
      if (this.at + 1 < this.entries.length) this.at++;
      else if (this.repeat === "all" && this.entries.length) {
        this.at = 0;
        if (this.shuffled) {
          const last = this.entries.at(-1);
          this.at = Math.floor(this.chance() * Math.max(1, this.entries.length - 1)); // any but the one just heard
          if (this.entries[this.at] === last) this.at = 0;
          this.mix();
        }
      } else return undefined;
      return this.current;
    }

    previous() {
      if (this.at > 0) this.at--;
      else if (this.repeat === "all" && this.entries.length) this.at = this.entries.length - 1;
      return this.current;
    }

    go(at) {
      this.at = at;
      return this.current;
    }

    /** Put these right after the current one. */
    addNext(items) {
      const from = this.entries[this.at]?.n ?? -1;
      const until = this.entries.reduce((least, { n }) => (n > from ? Math.min(least, n) : least), from + 1);
      const list = Array.from(items);
      this.entries.splice(this.at + 1, 0, ...list.map((item, k) => ({ item, n: from + ((until - from) * (k + 1)) / (list.length + 1) })));
      if (this.at < 0 && list.length) this.at = 0;
    }

    addLast(items) {
      let n = this.entries.reduce((most, one) => Math.max(most, one.n), -1);
      for (const item of items) this.entries.push({ item, n: ++n });
      if (this.at < 0 && this.entries.length) this.at = 0;
    }

    /** Take one out, any but the current one. */
    remove(at) {
      if (at === this.at) return;
      this.entries.splice(at, 1);
      if (at < this.at) this.at--;
    }

    /** Move one to another place. */
    move(from, to) {
      const [one] = this.entries.splice(from, 1);
      this.entries.splice(to, 0, one);
      if (from === this.at) this.at = to;
      else if (from < this.at && to >= this.at) this.at--;
      else if (from > this.at && to <= this.at) this.at++;
      if (!this.shuffled) this.entries.forEach((entry, n) => (entry.n = n));
    }

    /** Leave only the current one. */
    clear() {
      this.entries = this.entries.slice(this.at, this.at + 1);
      this.at = this.entries.length - 1;
    }

    /** What to remember of it: up to `most` entries around the current one. `name` gives an item's lasting name. */
    keep(name, most) {
      const from = Math.max(0, this.at - Math.floor(most / 20));
      const some = this.entries.slice(from, from + most);
      return { items: some.map(({ item }) => name(item)), order: this.shuffled ? some.map(({ n }) => n) : undefined, at: this.at - from, shuffled: this.shuffled, repeat: this.repeat };
    }

    /** As it was. Of the items those that are not here any more are undefined, and left out. */
    restore({ order, at, shuffled, repeat }, items) {
      this.entries = items.map((item, k) => ({ item, n: order?.[k] ?? k })).filter(({ item }) => item !== undefined);
      const gone = items.slice(0, at).filter((item) => item === undefined).length;
      this.at = Math.min(at - gone, this.entries.length - 1);
      Object.assign(this, { shuffled, repeat });
    }
  }

  qaudio.Queue = Queue;
})(typeof window === "undefined" ? globalThis : window);
