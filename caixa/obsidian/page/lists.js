// The tags of a vault, and the calendar of its daily notes.
"use strict";

{
  const { h } = reader;

  /** All tags by their folded names, each with its notes and with those of the tags within it: `boat` has those of `boat/repairs`. */
  reader.Vault.prototype.tagged = function () {
    if (this.byTag) return this.byTag;
    this.byTag = new Map();
    for (const [name, numbers] of this.tags) {
      const parts = name.split("/");
      parts.forEach((_, deep) => {
        const upTo = parts.slice(0, deep + 1).join("/"), key = reader.folded(upTo);
        if (!this.byTag.has(key)) this.byTag.set(key, { name: upTo, deep, notes: new Set() });
        for (const number of numbers) this.byTag.get(key).notes.add(number);
      });
    }
    return this.byTag;
  };

  const tags = (vault) => {
    const order = new Intl.Collator("en", { numeric: true });
    const all = [...vault.tagged()].map(([key, one]) => [key.split("/"), one]);
    all.sort(([a], [b]) => { for (let i = 0; ; i++) if (a[i] !== b[i]) return a[i] === undefined ? -1 : b[i] === undefined ? 1 : order.compare(a[i], b[i]) || (a[i] < b[i] ? -1 : 1); });
    return [h("h1", {}, "Tags"), h("ul", { class: "tags" }, all.map(([, one]) => h("li", { class: `in-${Math.min(one.deep, 3)}` },
      h("a", { class: "entry", href: reader.find.address(vault, "tag", one.name) }, h("span", { class: "text tag" }, `#${one.name}`), h("span", { class: "many" }, reader.number(one.notes.size))))))];
  };

  // --- the calendar ---

  const DAYS = "Sunday Monday Tuesday Wednesday Thursday Friday Saturday".split(" ");
  /** The day a week begins with where the reader lives: 0 for Sunday. */
  const begins = () => {
    const here = new Intl.Locale(navigator.language);
    return ((here.getWeekInfo?.() ?? here.weekInfo)?.firstDay ?? 1) % 7;
  };

  const month = (vault, days, year, one, first) => {
    const said = `${year}-${String(one).padStart(2, "0")}`, week = [...DAYS.keys()].map((k) => (k + first) % 7);
    const date = (day) => new Date(Date.UTC(Number(year), one - 1, day));
    const empty = (date(1).getUTCDay() - first + 7) % 7, last = new Date(Date.UTC(Number(year), one, 0)).getUTCDate();
    const cells = Array.from({ length: Math.ceil((empty + last) / 7) * 7 }, (_, at) => {
      const day = at - empty + 1;
      if (day < 1 || day > last) return h("td", {});
      const full = `${said}-${String(day).padStart(2, "0")}`, number = days.get(full);
      return h("td", {}, number === undefined ? h("span", {}, day) : h("a", { href: vault.address(number), "aria-label": reader.day(full) }, day));
    });
    return h("table", { class: "month" }, h("caption", {}, reader.day(said).split(" ")[0]),
      h("thead", {}, h("tr", {}, week.map((k) => h("th", { scope: "col", abbr: DAYS[k] }, DAYS[k].slice(0, 2))))),
      h("tbody", {}, Array.from({ length: cells.length / 7 }, (_, row) => h("tr", {}, cells.slice(row * 7, row * 7 + 7)))));
  };

  const calendar = (vault, asked) => {
    const days = new Map(), many = new Map();
    for (const [number, day] of vault.daily) {
      if (days.has(day)) continue; // (two notes for a day: the first)
      days.set(day, number);
      many.set(day.slice(0, 4), (many.get(day.slice(0, 4)) ?? 0) + 1);
    }
    const years = [...many.keys()].sort(), year = many.has(asked) ? asked : years.at(-1), first = begins();
    return [h("h1", {}, "Calendar"),
      h("ul", { class: "years" }, years.map((one) => h("li", {}, h("a", { class: "entry", href: reader.address({ vault: vault.name, show: "calendar", year: one }), "aria-current": one === year ? "true" : null },
        h("span", {}, one), h("span", { class: "many" }, reader.number(many.get(one))))))),
      h("div", { class: "months" }, Array.from({ length: 12 }, (_, one) => month(vault, days, year, one + 1, first)))];
  };

  reader.lists = {
    /** What there is to list in a vault: its name in the address, its title, its number, and what shows it. */
    of: (vault) => [
      vault.tags.length > 0 && { key: "tags", title: "Tags", many: vault.tagged().size, view: tags },
      vault.daily.length > 0 && { key: "calendar", title: "Calendar", many: new Set(vault.daily.map(([, day]) => day)).size, view: calendar },
    ].filter(Boolean),
  };
}
