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

  /** Times are minutes since 2000: now, and when a day begins where the reader is (20260101; one after the month's last is
   * the first of the next). */
  const FIRST = Date.UTC(2000, 0, 1) / 60000;
  qaudio.minutes = () => Math.floor(Date.now() / 60000 - FIRST);
  qaudio.dawn = (day) => new Date(Math.floor(day / 10000), (Math.floor(day / 100) % 100) - 1, day % 100).getTime() / 60000 - FIRST;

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
  const SOLID = {
    play: "M7 4.5v15l12.5-7.5z",
    pause: "M6.5 4.5h4v15h-4zM13.5 4.5h4v15h-4z",
    next: "M5 5v14l9.5-7zM16 5h3v14h-3z",
    previous: "M19 5v14l-9.5-7zM5 5h3v14h-3z",
    more: "M4.5 10.5h3v3h-3zM10.5 10.5h3v3h-3zM16.5 10.5h3v3h-3z",
  };
  const LINES = {
    shuffle: "M3 7h3c4.5 0 6 10 10.5 10H21M18 14l3 3-3 3M3 17h3c1.7 0 3-1.4 4.1-3.2M12.9 10.2C14 8.4 15 7 16.5 7H21M18 4l3 3-3 3",
    repeat: "M17 2.5L20.5 6 17 9.5M20 6H8a4.5 4.5 0 0 0-4.5 4.5V12M7 21.5L3.5 18 7 14.5M4 18h12a4.5 4.5 0 0 0 4.5-4.5V12",
    search: "M16 16l4.5 4.5M10.5 17.5a7 7 0 1 1 0-14 7 7 0 0 1 0 14",
    columns: "M4 5h16v14H4zM9.3 5v14M14.7 5v14",
    back: "M5.5 7.2A8.6 8.6 0 1 1 3.4 13M5.8 2.8L5.2 7.6 10 8",
    forward: "M18.5 7.2A8.6 8.6 0 1 0 20.6 13M18.2 2.8L18.8 7.6 14 8",
    star: "M12 4l2.4 5.1 5.6.7-4.1 3.8 1.1 5.5-5-2.8-5 2.8 1.1-5.5L4 9.8l5.6-.7z",
    queue: "M4 6h16M4 12h16M4 18h9",
    add: "M12 5v14M5 12h14",
    loud: "M4 9.5h3.5L12 5.5v13l-4.5-4H4zM15.5 9a4.5 4.5 0 0 1 0 6M18 6.5a8 8 0 0 1 0 11",
    photo: "M4 7.5h3.5L9 5h6l1.5 2.5H20v11.5H4zM12 16a3.3 3.3 0 1 0 0-6.6 3.3 3.3 0 0 0 0 6.6",
    silent: "M4 9.5h3.5L12 5.5v13l-4.5-4H4zM16 9.5l5 5M21 9.5l-5 5",
  };

  /** One of the page's small drawings. It says nothing to a screen reader: its button does. */
  qaudio.icon = (name) => {
    const [svg, path] = ["svg", "path"].map((tag) => document.createElementNS(SVG, tag));
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", SOLID[name] ? "icon solid" : "icon");
    svg.setAttribute("aria-hidden", "true");
    path.setAttribute("d", SOLID[name] || LINES[name]);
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
