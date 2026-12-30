// Beside a note: its headings, which notes link to it, its properties, and its dates.
"use strict";

{
  const { h } = reader;
  const SOME = 50; // notes that link here, before one asks for the others

  const part = (name, many, ...inside) => h("section", {}, h("h2", {}, name, " ", many !== null && h("span", { class: "many" }, reader.number(many))), ...inside);

  const headings = (vault, number, note) => {
    const top = Math.min(...note.headings.map(([level]) => level));
    return part("On this page", null, h("ul", {}, note.headings.map(([level, words], at) =>
      h("li", { class: `in-${Math.min(level - top, 3)}` }, h("a", { href: vault.address(number, `h${at}`, note.on) }, words)))));
  };

  /** A line of another note, with the words that lead here marked. */
  const line = ([, around, shown, property]) => {
    if (property) return h("p", {}, `${around}: `, h("mark", {}, shown));
    const at = around.indexOf(shown);
    return at < 0 ? h("p", {}, around) : h("p", {}, around.slice(0, at), h("mark", {}, shown), around.slice(at + shown.length));
  };

  const back = (vault, note) => {
    const from = new Map(); // a note's number → its lines
    for (const one of note.back) from.set(one[0], [...(from.get(one[0]) ?? []), one]);
    return part("Linked from", from.size, reader.listed("back", [...from], SOME, ([number, lines]) => h("a", { href: vault.address(number) },
      h("strong", {}, vault.title(number)), " ", h("span", { class: "quiet" }, vault.folder(number)), ...lines.map(line))));
  };

  const value = (vault, one) => {
    if (Array.isArray(one)) return reader.note.way(vault, one[1], one[0]);
    return /^https?:\/\/\S+$/.test(one) ? reader.note.outside(h("a", { href: one }, one)) : one;
  };

  const properties = (vault, note) => part("Properties", null, h("dl", {}, note.properties.flatMap(([name, said]) =>
    [h("dt", {}, name), ...(said.length ? said : [""]).map((one) => h("dd", {}, value(vault, one) || "\u2013"))])));

  const dates = (vault, number, note) => {
    const written = vault.written[number], changed = vault.changed[number];
    return part("Dates", null, h("dl", {},
      written && [h("dt", {}, "Written"), h("dd", {}, `${reader.day(written)}${note.time ? `, ${note.time}` : ""}`, vault.weak.has(number) && h("span", { class: "quiet" }, " by the date of its file"))],
      changed && [h("dt", {}, "Changed"), h("dd", {}, reader.day(changed))]));
  };

  /** `versions`: how many there were, also beside one that is no more. */
  reader.beside = (vault, number, note, versions) => h("aside", { class: "beside", "aria-label": "About this note" },
    note.headings.length > 1 && headings(vault, number, note),
    note.back.length > 0 && back(vault, note),
    note.properties.length > 0 && properties(vault, note),
    !note.on && (vault.written[number] || vault.changed[number]) && dates(vault, number, note),
    versions > 1 && reader.earlier.beside(vault, number, versions, note.on));
}
