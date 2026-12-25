// qaudio's page. Plain scripts on one name, `qaudio`: a page opened from a folder may load neither
// modules nor data, so every file here is a script, and the data files call back into this one.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});

  // --- data files ---

  const NOTHING = Symbol("nothing");

  /** A data file hands over what it holds: the script that is running takes it. */
  qaudio.take = (data) => (root.document.currentScript.taken = data);

  /** Load a data file; what comes back is what it handed over. */
  qaudio.load = (path) =>
    new Promise((resolve, reject) => {
      const script = document.createElement("script");
      const failed = () => reject(new Error(`${decodeURIComponent(path.split("?")[0])} could not be read`));
      script.taken = NOTHING;
      script.src = path;
      script.onload = () => (script.taken === NOTHING ? failed() : resolve(script.taken), script.remove());
      script.onerror = () => (failed(), script.remove());
      document.head.append(script);
    });

  // --- text ---

  const LETTERS = { ß: "ss", ø: "o", ł: "l", đ: "d", ð: "d", þ: "th", æ: "ae", œ: "oe", ı: "i" };

  /** Without capitals or accents: `São` as `sao`. The same as qaudio's own `words.fold`. */
  qaudio.fold = (text) => {
    text = text.toLowerCase();
    if (/^[\x00-\x7f]*$/.test(text)) return text;
    return text
      .normalize("NFKD")
      .replace(/\p{Mn}/gu, "")
      .replace(/[ßøłđðþæœı]/g, (letter) => LETTERS[letter]);
  };

  /** The words, each after one space, so that ` word` finds the start of a word. */
  qaudio.words = (text) => {
    const found = qaudio.fold(text).replace(/[^\p{L}\p{N}]+/gu, " ").trim();
    return found && ` ${found}`;
  };

  /** A name as names are compared (the Rules, section 6; the same as qaudio's own `names.key`). */
  qaudio.key = (name) => {
    const plain = name.replace(/&| \+ /g, " and ").replace(/,\s*the\s*$/i, "");
    const words = qaudio.words(plain).trim().split(" ");
    if (words.length > 1 && words[0] === "the") words.shift();
    return words.join("") || qaudio.fold(name).trim();
  };

  // --- numbers and dates ---

  /** A number as people write it: 100,000. */
  qaudio.number = (value) => value.toLocaleString("en-US");

  /** `12 songs`, from the word for one and for several. */
  qaudio.count = (value, [one, several]) => `${qaudio.number(value)} ${value === 1 ? one : several}`;

  /** `3:07`, or `1:02:45`. */
  qaudio.time = (seconds) => {
    const whole = Math.max(0, Math.floor(seconds || 0));
    const [hours, minutes, rest] = [Math.floor(whole / 3600), Math.floor(whole / 60) % 60, whole % 60];
    const two = (n) => String(n).padStart(2, "0");
    return hours ? `${hours}:${two(minutes)}:${two(rest)}` : `${minutes}:${two(rest)}`;
  };

  /** How long something is, in words: `48 min`, `3 h 12 min`, `4.2 days`. */
  qaudio.long = (seconds) => {
    const minutes = Math.round(seconds / 60);
    if (minutes < 1) return "less than a minute";
    if (minutes < 60) return `${minutes} min`;
    if (minutes < 2880) return `${Math.floor(minutes / 60)} h${minutes % 60 ? ` ${minutes % 60} min` : ""}`;
    return `${(minutes / 1440).toFixed(1)} days`;
  };

  qaudio.MONTHS = "January February March April May June July August September October November December".split(" ");

  /** `17 June 1942`, as far as it is known, from a date's number 19420617; nothing for 0. */
  qaudio.day = (date) => {
    const [year, month, day] = [Math.floor(date / 10000), Math.floor(date / 100) % 100, date % 100];
    return [day || "", month ? qaudio.MONTHS[month - 1] : "", year || ""].filter(Boolean).join(" ");
  };

  // --- the page ---

  /** Make an element: `make("a.tile", { href }, "text", child)`. */
  qaudio.make = (what, about, ...inside) => {
    const [tag, ...classes] = what.split(".");
    const element = document.createElement(tag);
    if (classes.length) element.className = classes.join(" ");
    for (const [name, value] of Object.entries(about || {})) {
      if (value === undefined || value === null || value === false) continue;
      if (name.startsWith("on")) element.addEventListener(name.slice(2), value);
      else if (name in element && typeof value !== "string") element[name] = value;
      else element.setAttribute(name, value === true ? "" : value);
    }
    element.append(...inside.flat(Infinity).filter((one) => one !== null && one !== undefined && one !== false));
    return element;
  };

  const SVG = "http://www.w3.org/2000/svg";
  const DRAWN = {
    play: "M7 4.5v15l12.5-7.5z",
    pause: "M6.5 4.5h4v15h-4zM13.5 4.5h4v15h-4z",
    next: "M5 5v14l9.5-7zM16 5h3v14h-3z",
    previous: "M19 5v14l-9.5-7zM5 5h3v14h-3z",
    queue: "M4 6h16v2H4zM4 11h16v2H4zM4 16h10v2H4z",
    shuffle: "M4 7h3.6l8 10H20v2h-5.4l-8-10H4zM14.6 7H20v2h-4.4l-1.7 2.1-1.3-1.6zM4 17h3.6l1.7-2.1 1.3 1.6L8.6 19H4z",
    repeat: "M7 6h9V3.5L20 7l-4 3.5V8H8v4H6V7zM17 18H8v2.5L4 17l4-3.5V16h8v-4h2v5z",
    loud: "M4 9.5h3.5L12 5.5v13l-4.5-4H4zM14.5 8.5a5 5 0 0 1 0 7M16.8 6a8.4 8.4 0 0 1 0 12",
    silent: "M4 9.5h3.5L12 5.5v13l-4.5-4H4zM15 9.5l5 5M20 9.5l-5 5",
    more: "M5 10.5h3v3H5zM10.5 10.5h3v3h-3zM16 10.5h3v3h-3z",
  };

  /** One of the page's small drawings. It says nothing to a screen reader: its button does. */
  qaudio.icon = (name) => {
    const [svg, path] = ["svg", "path"].map((tag) => document.createElementNS(SVG, tag));
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", `icon ${name}`);
    svg.setAttribute("aria-hidden", "true");
    path.setAttribute("d", DRAWN[name]);
    svg.append(path);
    return svg;
  };

  /** Where a file is, for a link: each part of its path made safe. */
  qaudio.address = (path) => path.split("/").map(encodeURIComponent).join("/");

  /** Remember something between visits, where the browser allows it. */
  qaudio.remember = (name, value) => {
    try {
      if (value === undefined) return JSON.parse(root.localStorage.getItem(`qaudio ${name}`));
      root.localStorage.setItem(`qaudio ${name}`, JSON.stringify(value));
    } catch (error) {
      return null;
    }
    return value;
  };
})(typeof window === "undefined" ? globalThis : window);
