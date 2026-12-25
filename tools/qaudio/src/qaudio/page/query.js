// The query: words and `field:value` pairs. This is the only place that reads and writes its form; the
// search box, saved queries and links all go through here.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});

  /** The fields, and what each is for. */
  const FIELDS = {
    artist: "what someone made or was a guest on",
    with: "anyone with a part in it: player, composer, conductor, host, cast",
    album: "an album",
    title: "words of the title",
    composer: "who wrote the music",
    show: "a show",
    station: "a station or network",
    genre: "a genre",
    year: "a year, or a range such as 1955..1965",
    date: "a year, a month, a day or a range",
    added: "when it came into the vault",
    played: "when it was played",
    plays: "how often it was played, such as 50..",
    stars: "its stars, such as 4..",
    heard: "yes or no",
    lyrics: "words of the song",
    playlist: "what is in a playlist",
    length: "how long it is, such as ..3:00",
    format: "the kind of file",
    missing: "what it does not say",
  };
  const MISSING = ["cover", "year", "genre", "artist", "album", "date"];
  const DAYS = new Set(["date", "added", "played"]);
  const NUMBERS = new Set(["plays", "stars"]);

  /** A query that cannot be read: what is wrong, and which part of the text it is. */
  class QueryError extends Error {
    constructor(message, from, to) {
      super(message);
      Object.assign(this, { from, to });
    }
  }

  /** Read a query. What comes back is its parts, all of which a recording must match: each is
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
        part.field = qaudio.fold(named[1]);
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
        if (part.field || qaudio.words(value)) part.values.push(value), part.exact.push(quoted);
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
      const at = Math.max(from, text.indexOf(value, from));
      return new QueryError(message, at, at + value.length);
    };
    const each = (read, message) => {
      part.values = part.values.map((value) => {
        const said = read(value);
        if (!said) throw wrong(message, value);
        if (said.from > said.to) throw wrong("This range ends before it begins.", value);
        return said.text;
      });
    };
    const oneOf = (known) =>
      (part.values = part.values.map((value) => {
        if (!known.includes(qaudio.fold(value))) throw wrong(`After “${part.field}:” there can be ${known.join(", ")}.`, value);
        return qaudio.fold(value);
      }));
    if (part.field === "year") each(years, "A year is written 1975; a range 1955..1965, 1990.. or ..1950.");
    else if (DAYS.has(part.field)) each(days, "A date is written 1942, 1942-06 or 1942-06-17; a range 1940..1945, 1950.. or ..1939.");
    else if (NUMBERS.has(part.field)) each(numbers, "A number is written 4; a range 10..20, 50.. or ..3.");
    else if (part.field === "length") each(lengths, "A length is written 3:30; a range 3:00..5:00, 20:00.. or ..3:00.");
    else if (part.field === "heard") oneOf(["yes", "no"]);
    else if (part.field === "missing") oneOf(MISSING);
  }

  // --- values ---

  const DAY = /^(\d{4})(?:-(\d{1,2})(?:-(\d{1,2}))?)?$/;

  /** `1942-06` as its first and last day, 19420601 and 19420630, and how it is written. */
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

  const year = (text) => (/^[1-9]\d{3}$/.test(text) ? { from: Number(text), to: Number(text), text } : null);
  const number = (text) => (/^\d{1,7}$/.test(text) ? { from: Number(text), to: Number(text), text: String(Number(text)) } : null);

  /** `3:00` or `1:02:45`: all of that second. */
  function length(text) {
    const found = /^(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)$/.exec(text);
    if (!found) return null;
    const seconds = Number(found[1] ?? 0) * 3600 + Number(found[2]) * 60 + Number(found[3]);
    return { from: seconds, to: seconds + 0.999, text: qaudio.time(seconds) };
  }

  /** Reads one value, or a range of them: `a`, `a..b`, `a..`, `..b`. Null when it cannot be read. */
  const ranges = (read) => (text) => {
    const value = text.trim();
    const cut = value.indexOf("..");
    if (cut < 0) return read(value);
    const [first, last] = [value.slice(0, cut), value.slice(cut + 2)];
    const [from, to] = [first && read(first), last && read(last)];
    if ((!first && !last) || from === null || to === null) return null;
    return { from: from ? from.from : 0, to: to ? to.to : Infinity, text: `${from ? from.text : ""}..${to ? to.text : ""}` };
  };
  const [days, numbers, lengths, anyYears] = [day, number, length, year].map(ranges);
  /** `1975-1979`, too, is a range of years. */
  const years = (text) => anyYears(text.replace(/^\s*(\d{4})\s*[-–]\s*(\d{4})\s*$/, "$1..$2"));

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

  /** The part that finds one value: `pair("genre", "Jazz")`. */
  const pair = (field, value, not = false) => ({ field, values: [String(value)], not, exact: [false] });

  Object.assign(qaudio, { FIELDS, MISSING, QueryError });
  qaudio.query = { parse, write, writePart, pair, days, years, numbers, lengths };
})(typeof window === "undefined" ? globalThis : window);
