// What to suggest while a query is typed: the fields, then the values the library has.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const MOST = 9;
  const VALUES = ["person", "tag", "place", "album", "event", "camera"];

  /** The part of the text being typed: from where to where, its field, and the value so far. */
  function typed(text, at) {
    let from = 0;
    let quoted = false;
    let start = 0; // of the value
    let field = null;
    let not = false;
    for (let k = 0; k <= at; k++) {
      if (k === from) {
        quoted = false;
        not = text[k] === "-";
        const named = /^-?(\p{L}+):/u.exec(text.slice(k, k + 40));
        field = named && k + named[0].length <= at ? qfoto.fold(named[1]) : null;
        start = k + (field ? named[0].length : not ? 1 : 0);
        if (field) k = start;
      }
      if (k >= at) break;
      if (text[k] === "\\" && quoted) k++;
      else if (text[k] === '"') quoted = !quoted;
      else if (!quoted && /\s/.test(text[k])) from = k + 1;
      else if (!quoted && text[k] === "," && field) start = k + 1;
    }
    let to = at;
    while (to < text.length && !/\s/.test(text[to]) && !(field && text[to] === ",")) to++;
    return { from, start, to, field, not, value: text.slice(start, at).replace(/^"|"$/g, "").replace(/\\(.)/g, "$1") };
  }

  class Suggestions {
    constructor(search, trees) {
      Object.assign(this, { search, trees, counts: {} });
    }

    /** For the text with the caret at `at`: `{ text, field, count, about, from, to, insert }`, best first. */
    for(text, at) {
      const now = typed(text, at);
      const { field, from, start, to, not } = now;
      if (field) {
        const found = this.values(field, now.value).slice(0, MOST);
        return found.map((one) => ({ ...one, from: start, to, insert: `${qfoto.query.writePart(qfoto.query.pair(field, one.value)).slice(field.length + 1)} ` }));
      }
      const wanted = qfoto.fold(now.value);
      const sign = not ? "-" : "";
      const fields = Object.keys(qfoto.FIELDS)
        .filter((name) => name.startsWith(wanted) && this.has(name))
        .map((name) => ({ text: `${name}:`, about: qfoto.FIELDS[name], field: null, from, to, insert: `${sign}${name}:` }));
      if (!wanted || !qfoto.words(now.value)) return fields;
      const found = VALUES.flatMap((name) => this.values(name, now.value).slice(0, 4))
        .sort((a, b) => b.first - a.first || b.count - a.count)
        .map((one) => ({ ...one, from, to, insert: `${qfoto.query.writePart(qfoto.query.pair(one.field, one.value, not))} ` }));
      return [...fields.slice(0, 2), ...found].slice(0, MOST);
    }

    /** Whether the library has any of a field. */
    has(field) {
      if (field === "area") return false; // (the map writes it)
      return ["date", "kind", "missing"].includes(field) || this.values(field, "").length > 0;
    }

    /** The values of a field with a word that begins as typed: those that begin so first, then those
     * of most photos. */
    values(field, typed) {
      if (!Object.hasOwn(qfoto.FIELDS, field)) return [];
      const wanted = qfoto.words(typed);
      const all = this.all(field);
      const found = [];
      for (const one of all) {
        const at = wanted ? one.words.indexOf(wanted) : 0;
        if (at >= 0) found.push({ ...one, field, first: at === 0 ? 1 : 0 });
      }
      return field === "date" ? found : found.sort((a, b) => b.first - a.first || b.count - a.count);
    }

    all(field) {
      return (this.counts[field] ??= this.list(field).map((one) => ({ ...one, words: [one.text, ...(one.others ?? [])].map(qfoto.words).join("|") })));
    }

    list(field) {
      const { search, trees } = this;
      const { store } = search;
      if (field === "kind") return ["photo", "video"].map((value) => ({ text: value, value, count: 0 }));
      if (field === "missing") return qfoto.MISSING.map((value) => ({ text: value, value, count: 0 }));
      if (field === "album") return search.albums.map(({ levels, rows }) => ({ text: levels.at(-1), about: levels.slice(0, -1).join(" › ") || undefined, value: this.albums.part(levels).values[0], count: rows.length }));
      if (field === "date") {
        const years = new Map();
        for (const date of store.date) if (date) years.set(Math.floor(date / 1e10), (years.get(Math.floor(date / 1e10)) || 0) + 1);
        return [...years].sort(([a], [b]) => b - a).map(([year, count]) => ({ text: String(year), value: String(year), count }));
      }
      if (field === "area") return [];
      const tree = trees.get(field);
      const counts = trees.count(field, store.byDate);
      const others = (name) => (field === "person" && store.persons?.others(name)) || [];
      return tree.nodes.map((node, at) => ({
        text: node.name,
        others: others(node.name),
        about: node.up < 0 ? others(node.name).join(", ") || undefined : tree.path(node.up).join(" › "),
        get value() {
          return field === "event" ? node.name : tree.value(at);
        },
        count: counts[at],
      }));
    }
  }

  qfoto.Suggestions = Suggestions;
})(typeof window === "undefined" ? globalThis : window);
