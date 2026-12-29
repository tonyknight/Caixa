// Videos in any order, and the letters along a long list. An order is the name of a column, with a
// `-` before it for the other way round: `title`, `-year`.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});

  /** For each column a whole number for every video, and the greatest of them: what is not known. */
  const KEYS = {
    title(store) {
      const texts = Array.from({ length: store.count }, (_, row) => store.text(row));
      const sorted = Uint32Array.from(texts.keys()).sort((a, b) => (texts[a] < texts[b] ? -1 : texts[a] > texts[b] ? 1 : a - b));
      const key = new Uint32Array(store.count);
      let rank = 0;
      sorted.forEach((row, k) => (key[row] = !texts[row] ? store.count : k && texts[row] === texts[sorted[k - 1]] ? rank : (rank = k)));
      return [key, store.count];
    },
    artist: ({ centre, count, names }) => (centre ? [Uint32Array.from(centre, (name) => (name < 0 ? names.count : names.rank[name])), names.count] : [new Uint32Array(count), 0]),
    genre(store) {
      const words = store.genres.list.map((some) => (some.length ? qvideo.words(some[0]) : "\uffff"));
      const ranks = new Map([...new Set(words)].sort().map((one, k) => [one, k]));
      return [Uint32Array.from(store.genre, (set) => (store.genres.list[set].length ? ranks.get(words[set]) : ranks.size)), ranks.size];
    },
    year: (store) => numbers(store, (row) => Math.floor(store.date[row] / 10000)),
    date(store) {
      const key = new Uint32Array(store.count).fill(store.count);
      if (!store.byDay) return numbers(store, (row) => store.date[row]);
      store.order.forEach((row, k) => store.date[row] && (key[row] = k)); // (with the time of the day)
      return [key, store.count];
    },
    length: (store) => numbers(store, (row) => Math.round(store.length[row])),
    added: (store) => numbers(store, (row) => store.added[row]),
    plays: (store) => numbers(store, (row) => store.plays[row]),
    played: (store) => numbers(store, (row) => store.last[row]),
    stars: (store) => numbers(store, (row) => store.stars[row]),
  };

  function numbers(store, of) {
    const values = Float64Array.from({ length: store.count }, (_, row) => of(row) || Infinity);
    const key = qvideo.Store.ranks(values);
    const none = values.indexOf(Infinity);
    const most = none < 0 ? key.reduce((a, b) => Math.max(a, b), 0) + 1 : key[none];
    return [key, most];
  }

  function keyOf(store, column) {
    store.sorts ??= new Map();
    if (!store.sorts.has(column)) store.sorts.set(column, KEYS[column](store));
    return store.sorts.get(column);
  }

  /** `[column, whether the other way round]`; nothing for an order there is not. */
  const read = (sort) => {
    const [, back, column] = /^(-?)(\w+)$/.exec(sort ?? "") ?? [];
    return column && Object.hasOwn(KEYS, column) ? [column, Boolean(back)] : null;
  };

  /** These videos in an order. Those with the same value stay as they were; those without one come last. */
  function sorted(store, rows, sort) {
    const said = read(sort);
    if (!said || rows.length < 2) return rows;
    const [key, most] = keyOf(store, said[0]);
    return qvideo.Store.by(rows, said[1] ? key.map((one) => (one === most ? most : most - 1 - one)) : key, most);
  }

  /** What stands above a name in a register: its first letter, `#` for a number, `…` for what has neither. */
  const letter = (text) => {
    const [first] = qvideo.words(text).slice(1);
    return first === undefined ? "…" : /\p{N}/u.test(first) ? "#" : first.toUpperCase();
  };
  const MOST = 32; // letters that can stand one beneath another

  /** Where each letter of a sorted list begins: `[letter, place]`. `of(place)` is the letter of a place. */
  function letters(count, of) {
    const found = [];
    for (let at = 0; at < count; ) {
      const now = of(at);
      found.push([now, at]);
      let step = 1; // (equal ones stand together: most of them need not be looked at)
      while (at + step < count && of(at + step) === now) step *= 2;
      let [low, high] = [at + (step >> 1), Math.min(count, at + step)];
      while (high - low > 1) {
        const middle = (low + high) >> 1;
        if (of(middle) === now) low = middle;
        else high = middle;
      }
      at = high;
    }
    if (found.length <= MOST) return found;
    const ours = found.filter(([one]) => /^[A-Z#]$/.test(one));
    const other = found.find(([one, at]) => !/^[A-Z#]$/.test(one) && at > (ours.at(-1)?.[1] ?? -1));
    return other ? [...ours, ["…", other[1]]] : ours;
  }

  /** The letter of each place of a list of videos in an order, where it has one. */
  function letterOf(store, rows, sort) {
    const [column, back] = read(sort) ?? [store.byDay ? "date" : "artist", false];
    if (back) return null;
    if (column === "title") return (k) => letter(store.title(rows[k]));
    if (column === "artist") return (k) => (store.centre[rows[k]] < 0 ? "…" : letter(store.names.sort[store.centre[rows[k]]]));
    return null;
  }

  qvideo.sort = { read, sorted, letter, letters, letterOf };
})(typeof window === "undefined" ? globalThis : window);
