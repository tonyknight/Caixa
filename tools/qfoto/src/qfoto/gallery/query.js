// The query: words and `field:value` pairs. This is the only place that reads and writes its form;
// the panels, the search box, smart albums, the map and links all go through here.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});

  /** The fields, and what each is for. */
  const FIELDS = {
    person: "someone named in the photo",
    tag: "a tag, and those beneath it",
    place: "a place, city, state or country",
    camera: "a camera, or its maker",
    event: "an event",
    album: "an album",
    date: "a year, a month, a day or a range",
    kind: "photo or video",
    area: "a part of the map",
    missing: "what a photo does not say",
  };
  const MISSING = ["date", "place", "person", "caption", "tag", "camera", "position"];
  const NESTED = new Set(["tag", "place", "camera"]);

  /** A query that cannot be read: what is wrong, and which part of the text it is. */
  class QueryError extends Error {
    constructor(message, from, to) {
      super(message);
      Object.assign(this, { from, to });
    }
  }

  /** Read a query. What comes back is its parts, all of which a photo must match: each is
   * `{ field, values, not, exact, from, to }`, where any one of `values` is enough. A part of plain
   * words has no field, and `exact` says which of them were in quotes. */
  function parse(text) {
    const parts = [];
    let at = 0;
    const space = () => /\s/.test(text[at] || "");
    while (at < text.length) {
      if (space()) {
        at++;
        continue;
      }
      const part = { field: null, values: [], not: false, exact: [], from: at, to: 0 };
      if (text[at] === "-") (part.not = true), at++;
      const named = /^(\p{L}+):/u.exec(text.slice(at, at + 40));
      if (named) {
        part.field = qfoto.fold(named[1]);
        if (!Object.hasOwn(FIELDS, part.field)) {
          const known = Object.keys(FIELDS).join(", ");
          const why = `There is no “${named[1]}”. There are ${known}. To look for the words themselves, put them in quotes.`;
          throw new QueryError(why, at, at + named[0].length);
        }
        at += named[0].length;
      }
      const first = at;
      for (;;) {
        const from = at;
        const quoted = text[at] === '"';
        const value = quoted ? inQuotes() : plain();
        if (part.field && !value.trim()) {
          if (at === first) throw new QueryError(`Something is missing after “${part.field}:”.`, part.from, Math.max(at, first));
          throw new QueryError("Something is missing after the comma. A value with a comma or a space in it goes in quotes.", from - 1, from);
        }
        // (a sign by itself, such as & or a dash between words, is nothing to look for)
        if (part.field || qfoto.words(value)) part.values.push(value), part.exact.push(quoted);
        if (text[at] !== ",") break;
        at++;
      }
      part.to = at;
      if (part.field) check(part, first, at, text);
      if (part.values.length) parts.push(part);
    }
    return parts;

    function plain() {
      const from = at;
      while (at < text.length && !space() && text[at] !== ",") at++;
      return text.slice(from, at);
    }

    /** `"…"`: `\"` is a quote in it, and `\\` a backslash. Any other `\` stays. */
    function inQuotes() {
      const from = at++;
      let value = "";
      while (at < text.length && text[at] !== '"') {
        if (text[at] === "\\" && (text[at + 1] === '"' || text[at + 1] === "\\")) at++;
        value += text[at++];
      }
      if (at >= text.length) throw new QueryError("This quote is not closed.", from, text.length);
      at++;
      if (at < text.length && !space() && text[at] !== ",") {
        const start = at;
        plain();
        throw new QueryError("There should be a space after the quote.", start, at);
      }
      return value;
    }
  }

  /** Whether a field's values can be read, and their one way of being written. */
  function check(part, from, to, text) {
    const wrong = (message, value) => {
      const at = value === undefined ? from : Math.max(from, text.indexOf(value, from));
      return new QueryError(message, at, value === undefined ? to : at + value.length);
    };
    if (part.field === "date") {
      part.values = part.values.map((value) => {
        const read = range(value);
        if (!read) throw wrong("A date is written 2019, 2019-07 or 2019-07-04; a range 1990..1999, 2010.. or ..1950.", value);
        if (read.from > read.to) throw wrong("This range ends before it begins.", value);
        return read.text;
      });
    } else if (part.field === "kind" || part.field === "missing") {
      const known = part.field === "kind" ? ["photo", "video"] : MISSING;
      part.values = part.values.map((value) => {
        if (!known.includes(qfoto.fold(value))) throw wrong(`After “${part.field}:” there can be ${known.join(", ")}.`, value);
        return qfoto.fold(value);
      });
    } else if (part.field === "area") {
      const [south, west, north, east] = part.values.map(Number);
      const right = part.values.length === 4 && [south, north].every((n) => Math.abs(n) <= 90) && [west, east].every((n) => Math.abs(n) <= 180);
      if (!right || south > north) throw wrong("An area is four numbers: south, west, north and east.");
      part.values = [south, west, north, east].map(String);
    } else if (NESTED.has(part.field)) {
      for (const value of part.values) {
        if (levels(value).names.some((name) => !name)) throw wrong("One of the levels is empty.", value);
      }
    }
  }

  // --- values ---

  const DAY = /^(\d{4})(?:-(\d{1,2})(?:-(\d{1,2}))?)?$/;

  /** `2019-07` as its first and last day, 20190701 and 20190731, and how it is written. */
  function day(text) {
    const found = DAY.exec(text);
    if (!found) return null;
    const [year, month, date] = [found[1], found[2], found[3]].map((part) => (part === undefined ? 0 : Number(part)));
    const last = month ? new Date(Date.UTC(2000 + (year % 400), month, 0)).getUTCDate() : 31;
    if ((found[2] && (month < 1 || month > 12)) || (found[3] && (date < 1 || date > last)) || !year) return null;
    const two = (n) => String(n).padStart(2, "0");
    return {
      from: year * 10000 + (month || 1) * 100 + (date || 1),
      to: year * 10000 + (month || 12) * 100 + (date || 31),
      text: [found[1], ...(month ? [two(month)] : []), ...(date ? [two(date)] : [])].join("-"),
    };
  }

  /** The days a `date:` value covers; null when it cannot be read. */
  function range(text) {
    const value = text.trim();
    const cut = value.indexOf("..");
    if (cut < 0) return day(value);
    const [first, last] = [value.slice(0, cut), value.slice(cut + 2)];
    const [from, to] = [first && day(first), last && day(last)];
    if ((!first && !last) || from === null || to === null) return null;
    return { from: from ? from.from : 0, to: to ? to.to : 99999999, text: `${from ? from.text : ""}..${to ? to.text : ""}` };
  }

  /** `Places/France` as its levels; `top` when it begins with a `/`: from the top level only. In a
   * level's own name `/` is written `\/`. */
  function levels(value) {
    const names = [""];
    let k = 0;
    const top = value[0] === "/";
    if (top) k = 1;
    for (; k < value.length; k++) {
      if (value[k] === "\\" && (value[k + 1] === "/" || value[k + 1] === "\\")) names[names.length - 1] += value[++k];
      else if (value[k] === "/") names.push("");
      else names[names.length - 1] += value[k];
    }
    return { names: names.map((name) => name.trim()), top };
  }

  /** The other way: levels as the value of a `tag:`, `place:` or `camera:`. */
  const nested = (names, top = false) => (top ? "/" : "") + names.map((name) => name.replace(/[\\/]/g, "\\$&")).join("/");

  // --- writing ---

  function quote(value) {
    return `"${value.replace(/\\(?=["\\]|$)/g, "\\\\").replace(/"/g, '\\"')}"`;
  }

  /** One part as text. */
  function writePart(part) {
    const values = part.values.map((value, k) => {
      if (!part.field) return part.exact?.[k] ? quote(value) : value;
      return /[\s,]|^"/.test(value) ? quote(value) : value;
    });
    return `${part.not ? "-" : ""}${part.field ? `${part.field}:` : ""}${values.join(",")}`;
  }

  /** The query as text, in its one form. */
  const write = (parts) => parts.map(writePart).join(" ");

  /** The part that finds one value: `pair("person", "Ana Silva")`. */
  const pair = (field, value, not = false) => ({ field, values: [String(value)], not, exact: [false] });

  Object.assign(qfoto, { FIELDS, MISSING, QueryError });
  qfoto.query = { parse, write, writePart, pair, levels, nested, range };
})(typeof window === "undefined" ? globalThis : window);
