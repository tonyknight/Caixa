// A note as it was: the days on which it changed, and what it said then. Caixa has to be running for that, as it reads the history
// that the box keeps.
"use strict";

{
  const { h } = reader;
  const asked = new Map(); // what was asked already, by its address

  const once = (method, vault, number, more = {}) => {
    const params = { vault: vault.name, note: vault.notes[number], ...more }, key = JSON.stringify([method, params]);
    if (!asked.has(key)) asked.set(key, reader.ask(method, params).catch((error) => { asked.delete(key); throw error; }));
    return asked.get(key);
  };

  const list = (vault, number, days, on) => h("ul", {}, days.map(({ day, called, now }) => h("li", {},
    h("a", { href: vault.address(number, undefined, now ? undefined : day), "aria-current": (now ? !on : day === on) ? "true" : null },
      reader.day(day), now && h("span", { class: "quiet" }, " as it is now"),
      called !== vault.notes[number] && h("span", { class: "quiet" }, ` as ${called}`)))));

  reader.earlier = {
    /** The note as it was on that day. Its links say addresses; the page has numbers. */
    async note(vault, number, on) {
      if (!reader.served) throw new Error("Earlier versions can be read when Caixa is running");
      const note = await once("obsidian.version", vault, number, { day: on });
      const way = ([to, place]) => [typeof to === "string" ? vault.numbers.get(to) ?? -1 : to, place];
      return {
        ...note, on, back: [], links: note.links.map(way),
        properties: note.properties.map(([name, said]) => [name, said.map((one) => (Array.isArray(one) ? [one[0], way(one[1])] : one))]),
      };
    },

    /** What stands beside a note: how many versions there were, and their days when one asks for them. */
    beside(vault, number, many, on) {
      const into = h("div", {});
      const show = async (focus) => {
        try {
          const { days } = await once("obsidian.versions", vault, number);
          into.replaceChildren(list(vault, number, days, on));
          if (focus) into.querySelector("a")?.focus();
        } catch (error) { into.replaceChildren(h("p", { class: "quiet" }, `${error.message}.`)); }
      };
      if (!reader.served) into.append(h("p", { class: "quiet" }, "They can be read when Caixa is running."));
      else if (on) void show();
      else into.append(h("button", { class: "more", onclick: () => show(true) }, "Show the days"));
      return h("section", {}, h("h2", {}, "Versions ", h("span", { class: "many" }, reader.number(many))), into);
    },
  };
}
