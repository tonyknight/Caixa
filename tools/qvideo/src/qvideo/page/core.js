// qvideo's page. Plain scripts on one name, `qvideo`: a page opened from a folder may load neither
// modules nor data, so every file here is a script, and the data files call back into this one.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});

  // --- data files ---

  const NOTHING = Symbol("nothing");

  /** A data file hands over what it holds: the script that is running takes it. */
  qvideo.take = (data) => (root.document.currentScript.taken = data);

  /** Load a data file; what comes back is what it handed over. */
  qvideo.load = (path) =>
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

  /** Without capitals or accents: `São` as `sao`. The same as qvideo's own `words.fold`. */
  qvideo.fold = (text) => {
    text = text.toLowerCase();
    if (/^[\x00-\x7f]*$/.test(text)) return text;
    return text
      .normalize("NFKD")
      .replace(/\p{Mn}/gu, "")
      .replace(/[ßøłđðþæœı]/g, (letter) => LETTERS[letter]);
  };

  /** The words, each after one space, so that ` word` finds the start of a word. */
  qvideo.words = (text) => {
    const found = qvideo.fold(text).replace(/[^\p{L}\p{N}]+/gu, " ").trim();
    return found && ` ${found}`;
  };

  /** A name as names are compared (the Rules, section 8; the same as qvideo's own `names.key`). */
  qvideo.key = (name) => {
    const plain = name.replace(/&| \+ /g, " and ").replace(/,\s*the\s*$/i, "");
    const words = qvideo.words(plain).trim().split(" ");
    if (words.length > 1 && words[0] === "the") words.shift();
    return words.join("") || qvideo.fold(name).trim();
  };

  /** A person or a subject as tags are compared (the Rules, section 7). */
  qvideo.tagKey = (tag) => qvideo.words(tag).replaceAll(" ", "") || qvideo.fold(tag).trim();

  // --- numbers and dates ---

  /** A number as people write it: 100,000. */
  qvideo.number = (value) => value.toLocaleString("en-US");

  /** `12 videos`, from the word for one and for several. */
  qvideo.count = (value, [one, several]) => `${qvideo.number(value)} ${value === 1 ? one : several}`;

  /** `3:07`, or `1:02:45`. */
  qvideo.time = (seconds) => {
    const whole = Math.max(0, Math.floor(seconds || 0));
    const [hours, minutes, rest] = [Math.floor(whole / 3600), Math.floor(whole / 60) % 60, whole % 60];
    const two = (n) => String(n).padStart(2, "0");
    return hours ? `${hours}:${two(minutes)}:${two(rest)}` : `${minutes}:${two(rest)}`;
  };

  /** How long something is, in words: `48 min`, `3 h 12 min`, `4.2 days`. */
  qvideo.long = (seconds) => {
    const minutes = Math.round(seconds / 60);
    if (minutes < 1) return "less than a minute";
    if (minutes < 60) return `${minutes} min`;
    if (minutes < 2880) return `${Math.floor(minutes / 60)} h${minutes % 60 ? ` ${minutes % 60} min` : ""}`;
    return `${(minutes / 1440).toFixed(1)} days`;
  };

  qvideo.MONTHS = "January February March April May June July August September October November December".split(" ");

  /** `17 June 1942`, as far as it is known, from a date's number 19420617; nothing for 0. */
  qvideo.day = (date) => {
    const [year, month, day] = [Math.floor(date / 10000), Math.floor(date / 100) % 100, date % 100];
    return [day || "", month ? qvideo.MONTHS[month - 1] : "", year || ""].filter(Boolean).join(" ");
  };

  /** `18:30` from the second of a day; nothing for -1. */
  qvideo.clock = (second) => (second < 0 ? "" : `${String(Math.floor(second / 3600)).padStart(2, "0")}:${String(Math.floor(second / 60) % 60).padStart(2, "0")}`);

  /** Times are minutes since 2000: now, and when a day begins where the reader is (20260101; one after the month's last is
   * the first of the next). */
  const FIRST = Date.UTC(2000, 0, 1) / 60000;
  qvideo.minutes = () => Math.floor(Date.now() / 60000 - FIRST);
  qvideo.dawn = (day) => new Date(Math.floor(day / 10000), (Math.floor(day / 100) % 100) - 1, day % 100).getTime() / 60000 - FIRST;
  /** Today as it is written here: 20261229. */
  qvideo.today = () => {
    const now = new Date();
    return now.getFullYear() * 10000 + (now.getMonth() + 1) * 100 + now.getDate();
  };

  /** What to type for this vault: `qvideo scan '/Users/ana/Home Videos'`. Without its folder, where the page does not know it. */
  qvideo.command = (store, what) => {
    const { protocol, href } = root.location;
    if (protocol !== "file:") return `qvideo ${what}`;
    const folder = decodeURIComponent(new URL(store.base || ".", href).pathname).replace(/(.)\/$/, "$1").replace(/^\/(?=[A-Za-z]:)/, "");
    return `qvideo ${what} ${/^[\w@%+=:,./-]+$/.test(folder) ? folder : `'${folder.replaceAll("'", `'\\''`)}'`}`;
  };

  // --- the page ---

  /** Make an element: `make("a.tile", { href }, "text", child)`. */
  qvideo.make = (what, about, ...inside) => {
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
    full: "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5",
    window: "M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5",
    close: "M6 6l12 12M18 6L6 18",
  };

  /** One of the page's small drawings. It says nothing to a screen reader: its button does. */
  qvideo.icon = (name) => {
    const [svg, path] = ["svg", "path"].map((tag) => document.createElementNS(SVG, tag));
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", SOLID[name] ? "icon solid" : "icon");
    svg.setAttribute("aria-hidden", "true");
    path.setAttribute("d", SOLID[name] || LINES[name]);
    svg.append(path);
    return svg;
  };

  /** Where a file is, for a link: each part of its path made safe. */
  qvideo.address = (path) => path.split("/").map(encodeURIComponent).join("/");

  /** Remember something between visits, where the browser allows it. */
  qvideo.remember = (name, value) => {
    try {
      if (value === undefined) return JSON.parse(root.localStorage.getItem(`qvideo ${name}`));
      root.localStorage.setItem(`qvideo ${name}`, JSON.stringify(value));
    } catch (error) {
      return null;
    }
    return value;
  };
})(typeof window === "undefined" ? globalThis : window);
