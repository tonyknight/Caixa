// Finding notes: what is typed is read, titles and aliases are looked through at once, and the words of the notes as soon as they
// are there. `"in quotes"` belongs together; `tag:boat`, `folder:Projects` and `year:2020-2023` narrow it.
"use strict";

{
  const { h } = reader;
  const SOME = 50, LINES = 3, WIDE = 220; // notes at once, lines of each, and letters of a line

  /** As it is compared: without accents and capitals. Letter by letter it gives the same as at once. */
  const plain = (text) => (/^[\0-\x7f]*$/.test(text) ? text.toLowerCase() : text.normalize("NFD").replace(/\p{M}+/gu, "").toLowerCase().replaceAll("\u03c2", "\u03c3"));

  // --- the words of a note ---

  const WITHIN = new Set("a b strong i em s del ins u mark code span sub sup small kbd abbr q cite var samp bdi bdo wbr".split(" "));
  const SIGNS = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&nbsp;": " " };

  /** What is read on the page, a line for each paragraph, heading, item or cell. */
  const read = (html) => html
    .replace(/<\/?([a-z][a-z0-9]*)(?:"[^"]*"|[^">])*>/g, (_, tag) => (WITHIN.has(tag) ? "" : "\n"))
    .replace(/&(?:amp|lt|gt|quot|nbsp);/g, (sign) => SIGNS[sign]);

  /** The words of all notes, ready to be compared. They are read once, piece by piece, so that one can go on typing. */
  reader.Vault.prototype.said = function () {
    this.saying ??= Promise.all(this.pieces.map((_, piece) => this.held(piece).then(({ notes }) => notes.map((note) => plain(read(note.html))))))
      .then((pieces) => (this.words = pieces.flat()), (error) => { this.saying = null; throw error; });
    return this.saying;
  };

  // --- what is typed ---

  const parse = (typed) => {
    const parts = [];
    for (const [, field, quoted, bare] of typed.matchAll(/(?:(tag|folder|year):)?(?:"([^"]*)"?|([^\s"]+))/gi)) {
      const value = (quoted ?? bare).trim().replace(/\s+/g, " ");
      if (field) parts.push([field.toLowerCase(), value]);
      else if (quoted === undefined && /^(tag|folder|year):$/i.test(value)) parts.push([value.slice(0, -1).toLowerCase(), ""]);
      else if (quoted === undefined && /^#[^#]/.test(value)) parts.push(["tag", value]);
      else if (value) parts.push(["words", plain(value)]);
    }
    return parts;
  };

  /** What `tag:boat` is in the box: with quotes when there is a space in it. */
  const field = (name, value) => `${name}:${/[\s"]/.test(value) ? `"${value.replaceAll('"', "")}"` : value}`;

  // Each gives what tells whether a note is one of those, or what to say when there can be none.
  const fields = {
    tag(vault, value) {
      const name = value.replace(/^#/, "").replace(/\/+$/, "");
      const all = vault.tagged(), known = all.get(reader.folded(name));
      const some = known ? [known] : [...all.values()].filter((one) => plain(one.name) === plain(name));
      if (some.length) return (number) => some.some((one) => one.notes.has(number));
      return near("tag", name, [...all.values()].map((one) => one.name), (one) => `#${one}`);
    },
    folder(vault, value) {
      const wanted = `/${plain(value.replace(/^\/+|\/+$/g, ""))}/`, all = vault.folders();
      const some = new Set(all.filter((one) => `/${plain(one)}/`.includes(wanted)));
      if (some.size) return (number) => some.has(vault.folder(number));
      return near("folder", value, all, (one) => one);
    },
    year(vault, value) {
      const [, from, over, to] = /^(\d{4})?(\s*(?:-|\u2013|\.\.)\s*)?(\d{4})?$/.exec(value) ?? [];
      if (!(from || to) || (from && to && !over)) return { why: "A year is written year:2020, and several year:2020-2023." };
      return (number) => {
        const year = vault.written[number].slice(0, 4);
        return year !== "" && year >= (from ?? "") && year <= (to ?? (over ? "9999" : from));
      };
    },
  };

  /** There is none of this name: those that have it in theirs. */
  const near = (name, value, all, shown) => ({
    why: `There is no ${name} called ${value}.`,
    near: all.filter((one) => plain(one).includes(plain(value))).slice(0, 12).map((one) => [shown(one), field(name, one)]),
  });

  // --- what is found ---

  const newest = (vault) => (a, b) => vault.written[b].localeCompare(vault.written[a]) || a - b;

  /** The names of all notes, ready to be compared. */
  const names = (vault) => (vault.names ??= vault.notes.map((_, number) => plain([vault.title(number), ...(vault.aliases[number] ?? [])].join("\n"))));

  /** The notes that a search finds: by their names, and by their words when these are there. */
  const search = (vault, parts) => {
    const tests = [];
    for (const [name, value] of parts) {
      if (name === "words" || !value) continue;
      const test = fields[name](vault, value);
      if (test.why) return { named: [], said: [], ...test };
      tests.push(test);
    }
    const words = parts.filter(([name]) => name === "words").map(([, value]) => value);
    if (!tests.length && !words.length) return null;
    names(vault);
    const named = [], said = [], rank = new Map();
    for (let number = 0; number < vault.notes.length; number++) {
      if (!tests.every((test) => test(number))) continue;
      const name = vault.names[number];
      if (words.every((word) => name.includes(word))) {
        named.push(number);
        if (words.length) rank.set(number, Math.min(...name.split("\n").map((one) => (one === words.join(" ") ? 0 : one.startsWith(words[0]) ? 1 : 2))));
      } else if (vault.words && words.every((word) => vault.words[number].includes(word) || name.includes(word))) said.push(number);
    }
    const late = newest(vault);
    return { words, named: named.sort((a, b) => (rank.get(a) ?? 0) - (rank.get(b) ?? 0) || late(a, b)), said: said.sort(late) };
  };

  /** A line with the words in it marked, cut to what stands around the first of them. */
  const marked = (line, words) => {
    let made = "";
    const at = []; // where each letter of `made` stands in the line
    for (let i = 0; i < line.length;) {
      const letter = String.fromCodePoint(line.codePointAt(i)), said = plain(letter);
      for (let k = 0; k < said.length; k++) at.push(i);
      made += said;
      i += letter.length;
    }
    at.push(line.length);
    const places = [];
    for (const word of words) for (let from = made.indexOf(word); from >= 0; from = made.indexOf(word, from + word.length)) places.push([at[from], at[from + word.length]]);
    places.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
    let from = 0, to = line.length;
    if (line.length > WIDE) {
      from = Math.max(0, Math.min((places[0]?.[0] ?? 0) - 60, line.length - WIDE));
      if (from) from = line.indexOf(" ", from) + 1 || from;
      if (places[0]) from = Math.min(from, places[0][0]);
      to = from + WIDE < line.length ? line.lastIndexOf(" ", from + WIDE) : line.length;
      if (to <= from + WIDE / 2) to = Math.min(line.length, from + WIDE);
    }
    const parts = from ? ["\u2026"] : [];
    let done = from;
    for (const [begins, ends] of places) {
      if (begins < done || begins >= to) continue;
      parts.push(line.slice(done, begins), h("mark", {}, line.slice(begins, Math.min(ends, to))));
      done = Math.min(ends, to);
    }
    parts.push(line.slice(done, to), to < line.length ? "\u2026" : "");
    return parts.filter(Boolean);
  };

  /** The lines of a note that have the words: the one that has most of them, and others for those that are not in it. */
  const lines = (html, words) => {
    const all = read(html).split("\n").map((line) => line.trim()).filter(Boolean), kept = [];
    const having = all.map((line, at) => { const said = plain(line); return [at, words.filter((word) => said.includes(word))]; }).filter(([, some]) => some.length);
    let left = words;
    while (left.length && kept.length < LINES) {
      const best = having.reduce((a, b) => (b[1].filter((word) => left.includes(word)).length > a[1].filter((word) => left.includes(word)).length ? b : a), [-1, []]);
      if (best[0] < 0) break;
      kept.push(best[0]);
      left = left.filter((word) => !best[1].includes(word));
    }
    return kept.sort((a, b) => a - b).map((at) => all[at]);
  };

  // --- how it is shown ---

  const item = (vault, words, inside) => (number) => {
    const into = h("a", { href: vault.address(number) },
      h("strong", {}, ...marked(vault.title(number), words)), " ", h("span", { class: "quiet" }, vault.folder(number)),
      vault.written[number] && h("span", { class: "quiet when" }, reader.day(vault.written[number])));
    const alias = !inside && words.length && !words.every((word) => plain(vault.title(number)).includes(word))
      && vault.aliases[number]?.find((one) => words.some((word) => plain(one).includes(word)));
    if (alias) into.append(h("p", {}, "also called ", ...marked(alias, words)));
    if (inside) void vault.note(number).then((note) => into.append(...lines(note.html, words).map((line) => h("p", {}, ...marked(line, words)))));
    return into;
  };

  const HELP = [["\u201cin quotes\u201d", "words that belong together"], ["tag:boat", "the notes with a tag"], ["folder:Projects", "those of a folder"], ["year:2020-2023", "those written then"]];
  const help = () => h("dl", { class: "help" }, HELP.flatMap(([said, what]) => [h("dt", {}, h("code", {}, said)), h("dd", {}, what)]));

  const box = () => document.querySelector(".find input");

  /** What a search finds, as it is shown. `waiting`: the words of the notes are not there yet. */
  const view = (vault, typed, waiting, trouble) => {
    const found = search(vault, parse(typed));
    if (!found) return [h("h1", {}, "Search"), help()];
    const { named, said, words = [], why, near: others = [] } = found, all = named.length + said.length;
    const both = named.length > 0 && said.length > 0;
    return [
      h("h1", {}, why ? "Nothing found" : all ? reader.count(all, "note") : waiting ? "Searching\u2026" : "Nothing found"),
      (why || trouble) && h("p", { class: "said" }, why ?? trouble),
      others.length > 0 && h("p", { class: "said" }, others.map(([shown, asked]) => h("a", { href: reader.address({ vault: vault.name, find: asked }) }, shown))),
      both && h("h2", {}, "By name"),
      named.length > 0 && reader.listed("results", named, SOME, item(vault, words, false)),
      both && h("h2", {}, "In the text"),
      said.length > 0 && reader.listed("results", said, SOME, item(vault, words, true)),
      !all && !waiting && !others.length && help(),
    ];
  };

  const painted = () => new Promise((done) => requestAnimationFrame(() => setTimeout(done)));

  /** Say how many there are, also to who does not see it. */
  const tell = (shown) => { if (shown && box()) document.querySelector(".find [role=status]").textContent = document.querySelector(".middle h1").textContent; };

  reader.find = {
    /** Show what is found: names at once, and all when the words are there. `show` puts it on the page, and says whether it is
     * still wanted. */
    async show(vault, typed, show) {
      if (parse(typed).some(([name]) => name === "words") && !vault.words) {
        if (!show(view(vault, typed, true))) return;
        await painted(); // (what is found by its name is to be seen before the others are read)
        const trouble = await vault.said().then(() => undefined, (error) => `The words of the notes could not be searched: ${error.message}.`);
        tell(show(view(vault, typed, false, trouble)));
      } else tell(show(view(vault, typed, false)));
    },

    address: (vault, name, value) => reader.address({ vault: vault.name, find: field(name, value) }),

    /** The box to type in. The first letter makes a step in the browser's history, the others stay on it. */
    box(vault) {
      const type = () => {
        const address = input.value.trim() ? reader.address({ vault: vault.name, find: input.value }) : reader.address({ vault: vault.name });
        if (reader.here().find === undefined) history.pushState({ typed: true }, "", address);
        else history.replaceState({ typed: history.state?.typed }, "", address);
        reader.again(0);
      };
      const input = h("input", { type: "search", placeholder: "Search", "aria-label": `Search ${vault.name}`, autocomplete: "off", spellcheck: "false", oninput: type });
      setTimeout(() => names(vault), 200); // (so that the first letter need not wait for it)
      return h("search", { class: "find" }, input, h("p", { role: "status" }));
    },

    /** The box says what is shown. */
    says(typed) {
      if (box() && box().value !== typed) box().value = typed;
    },
  };

  // --- by keyboard: "/" to the box, Enter to the first note, arrows through what was found, Escape back ---

  addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
    const at = document.activeElement, typing = at?.matches("input, textarea, select, [contenteditable]");
    if (event.key === "/" && !typing && box()) {
      event.preventDefault();
      scrollTo(0, scrollY);
      box().focus();
      return box().select();
    }
    const all = [...document.querySelectorAll(".results > li > a")], number = all.indexOf(at);
    if (at !== box() && number < 0) return;
    if (event.key === "Enter" && at === box()) all[0]?.click();
    else if (event.key === "ArrowDown") all[number + 1]?.focus();
    else if (event.key === "ArrowUp" && number >= 0) (all[number - 1] ?? box()).focus();
    else if (event.key === "Escape" && reader.here().find !== undefined) {
      at.blur();
      if (history.state?.typed) history.back();
      else location.hash = reader.address({ vault: reader.here().vault });
    } else return;
    event.preventDefault();
  });
}
