// qfoto's gallery. Plain scripts on one name, `qfoto`: a page opened from a folder may load neither
// modules nor data, so every file here is a script, and the data files call back into this one.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});

  // --- the data files call these ---

  const waiting = new Map(); // "piece 3" -> what to do with it
  let manifest = null;
  qfoto.manifest = (said) => (manifest = said);
  qfoto.said = () => manifest;
  for (const kind of ["piece", "full"]) {
    qfoto[kind] = (number, data) => arrived(`${kind} ${number}`, data);
  }
  qfoto.albums = (data) => arrived("albums", data);
  qfoto.people = (data) => arrived("people", data);
  qfoto.world = (name, data) => arrived(`world ${name}`, data);

  function arrived(name, data) {
    const take = waiting.get(name);
    waiting.delete(name);
    if (take) take(data);
  }

  /** Load a data file, a script that hands over `name`; what comes back is what it handed over. */
  qfoto.load = (path, name) =>
    new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = path;
      script.onload = () => (waiting.has(name) ? script.onerror() : script.remove());
      script.onerror = () => {
        waiting.delete(name);
        script.remove();
        reject(new Error(`${path} could not be read`));
      };
      waiting.set(name, resolve);
      document.head.append(script);
    });

  /** Where `qfoto serve` takes changes of albums; nothing when they cannot be changed here, as when the
   * page was opened from its folder. */
  qfoto.changes = root.document?.querySelector('meta[name="qfoto-changes"]')?.content;

  /** Whether this is `qfoto serve`, which serves the photos and nothing beside them. */
  qfoto.served = Boolean(root.document?.querySelector('meta[name="qfoto-served"]'));

  // --- text ---

  const LETTERS = { ß: "ss", ø: "o", ł: "l", đ: "d", ð: "d", þ: "th", æ: "ae", œ: "oe", ı: "i" };

  /** Without capitals or accents: `São` as `sao`. The same as qfoto's own `words.fold`. */
  qfoto.fold = (text) => {
    text = text.toLowerCase();
    if (/^[\x00-\x7f]*$/.test(text)) return text;
    return text
      .normalize("NFKD")
      .replace(/\p{Mn}/gu, "")
      .replace(/[ßøłđðþæœı]/g, (letter) => LETTERS[letter]);
  };

  /** The words, each after one space, so that ` word` finds the start of a word. */
  qfoto.words = (text) => {
    const found = qfoto.fold(text).replace(/[^\p{L}\p{N}]+/gu, " ").trim();
    return found && ` ${found}`;
  };

  // --- dates ---

  const MONTHS = "January February March April May June July August September October November December".split(" ");

  /** `July 2023`, `2023` or `Undated`, from a date's number. */
  qfoto.month = (date) => {
    const year = Math.floor(date / 1e10);
    const month = Math.floor(date / 1e8) % 100;
    return !year ? "Undated" : month ? `${MONTHS[month - 1]} ${year}` : String(year);
  };

  /** `4 July 2023`, as far as it is known. */
  qfoto.day = (date) => {
    const day = Math.floor(date / 1e6) % 100;
    return day ? `${day} ${qfoto.month(date)}` : qfoto.month(date);
  };

  qfoto.MONTHS = MONTHS;

  // --- the page ---

  /** Make an element: `make("a.tile", { href }, "text", child)`. */
  qfoto.make = (what, about, ...inside) => {
    const [tag, ...classes] = what.split(".");
    const element = document.createElement(tag);
    if (classes.length) element.className = classes.join(" ");
    for (const [name, value] of Object.entries(about || {})) {
      if (value === undefined || value === null || value === false) continue;
      if (name.startsWith("on")) element.addEventListener(name.slice(2), value);
      else if (name in element && typeof value !== "string") element[name] = value;
      else element.setAttribute(name, value === true ? "" : value);
    }
    element.append(...inside.flat().filter((one) => one !== null && one !== undefined && one !== false));
    return element;
  };

  /** Where a file of the library is, for a link: each part of its path made safe. */
  qfoto.address = (path) => path.split("/").map(encodeURIComponent).join("/");

  /** Remember a choice between visits, where the browser allows it. */
  qfoto.remember = (name, value) => {
    try {
      const key = `qfoto ${manifest ? manifest.library : ""} ${name}`;
      if (value === undefined) return JSON.parse(root.localStorage.getItem(key));
      root.localStorage.setItem(key, JSON.stringify(value));
    } catch (error) {
      return null;
    }
    return value;
  };

  /** A number as people write it: 200,000. */
  qfoto.number = (value) => value.toLocaleString("en-US");
})(typeof window === "undefined" ? globalThis : window);
