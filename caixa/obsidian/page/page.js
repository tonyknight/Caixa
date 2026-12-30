// What is shown for an address, and coming back to where one was.
"use strict";

{
  const { h } = reader;
  const middle = document.querySelector(".middle");
  const opened = new Map(); // vaults, by name
  let turn = 0;

  const named = (title, ...inside) => {
    document.title = title;
    middle.replaceChildren(...inside.filter(Boolean));
  };

  const missing = (what, back) => named("Not found", h("div", { class: "nothing" }, h("p", {}, what), back));

  const vaults = () => named("Obsidian", h("h1", {}, "Obsidian"), h("ul", { class: "cards" }, reader.all.vaults.map((one) =>
    h("li", {}, h("a", { class: "card", href: reader.address({ vault: one.name }) }, h("strong", {}, one.name), h("span", { class: "quiet" }, reader.count(one.notes, "note")))))));

  const LATEST = 30;
  /** A vault's own page: the notes that changed last. */
  const home = (vault) => {
    const latest = vault.notes.map((_, number) => number).filter((number) => vault.changed[number] || vault.written[number])
      .sort((a, b) => (vault.changed[b] || vault.written[b]).localeCompare(vault.changed[a] || vault.written[a]) || a - b).slice(0, LATEST);
    named(vault.name, h("h1", {}, vault.name), h("p", { class: "said" }, reader.count(vault.notes.length, "note")),
      latest.length > 0 && h("h2", {}, "Changed last"),
      h("ul", { class: "rows" }, latest.map((number) => h("li", {}, h("a", { href: vault.address(number) },
        h("span", { class: "text" }, vault.title(number)), h("span", { class: "quiet" }, vault.folder(number)),
        h("span", { class: "quiet when" }, reader.day(vault.changed[number] || vault.written[number])))))));
  };

  /** Show what the address says. `y`: where one was on it, when one comes back. */
  const show = async (y) => {
    const mine = ++turn, said = reader.here(), all = reader.all.vaults;
    const name = said.vault ?? (all.length === 1 ? all[0].name : undefined);
    if (name === undefined) {
      reader.side.show(all, null);
      vaults();
      return scrollTo(0, y ?? 0);
    }
    const which = all.find((one) => one.name === name) ?? all.find((one) => reader.folded(one.name) === reader.folded(name));
    if (!which) { reader.side.show(all, null); return missing(`There is no vault called ${name}.`, h("a", { href: "#" }, "All vaults")); }
    if (!opened.has(which.name)) opened.set(which.name, reader.Vault.open(which));
    const vault = await opened.get(which.name);
    if (mine !== turn) return;
    if (said.find !== undefined) {
      reader.side.show(all, vault);
      reader.side.mark(vault);
      reader.find.says(said.find);
      const shown = (inside) => {
        if (mine !== turn) return false;
        named(`Search \u00b7 ${vault.name}`, ...inside);
        scrollTo(0, y ?? 0);
        reader.shown = { vault, find: said.find, whole: !!vault.words };
        return true;
      };
      return void await reader.find.show(vault, said.find, shown);
    }
    const list = said.note === undefined && reader.lists.of(vault).find((one) => one.key === said.show);
    const number = said.note === undefined ? undefined : vault.find(said.note);
    const note = number >= 0 ? await vault.note(number) : undefined;
    const was = note && said.on ? await reader.earlier.note(vault, number, said.on).catch((error) => error) : note;
    const made = note && !(was instanceof Error) && await reader.note.make(vault, number, was);
    if (mine !== turn) return;
    reader.side.show(all, vault);
    reader.side.mark(vault, note && number, list);
    reader.find.says("");
    if (was instanceof Error) missing(`${was.message}.`, h("a", { href: vault.address(number) }, "The note as it is now"));
    else if (note) named(`${vault.title(number)} \u00b7 ${vault.name}`, made, reader.beside(vault, number, was, note.versions));
    else if (list) named(`${list.title} \u00b7 ${vault.name}`, ...list.view(vault, said.year));
    else if (number === undefined) home(vault);
    else missing(`${said.note} is not in ${vault.name}.`, h("a", { href: reader.address({ vault: vault.name }) }, vault.name));
    if (y !== undefined) scrollTo(0, y);
    else if (!note || !reader.note.go(middle.querySelector(".content"), said.at)) scrollTo(0, 0);
    reader.shown = { vault, number };
  };

  const safely = (y) => show(y).catch((error) => { missing(`${error.message}.`); throw error; });
  reader.again = (y = scrollY) => safely(y);

  // Coming back: each step of the browser's history knows how far down one was.
  history.scrollRestoration = "manual";
  let kept;
  addEventListener("scroll", () => {
    clearTimeout(kept);
    kept = setTimeout(() => history.replaceState({ ...history.state, y: scrollY }, ""), 100);
  }, { passive: true });
  addEventListener("popstate", (event) => { clearTimeout(kept); safely(event.state?.y); });

  document.querySelector(".page").hidden = false;
  reader.ready = Promise.all([reader.load("vaults"), reader.load("people").catch(() => ({}))]).then(([all, people]) => {
    reader.all = all;
    reader.people = people;
    return safely(history.state?.y);
  });
}
