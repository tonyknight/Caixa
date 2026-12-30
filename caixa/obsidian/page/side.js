// The left side: the way back to the box, the vaults, and the folders of the one that is open.
"use strict";

{
  const { h } = reader;
  const SOME = 300; // notes of a folder that are listed at once

  /** Fill a list with the notes of a folder, some now and the others when one comes near them. */
  const list = (vault, notes, into) => {
    const more = (from) => {
      into.append(...notes.slice(from, from + SOME).map((number) => h("li", {},
        h("a", { class: `entry${vault.gone.has(number) ? " gone" : ""}`, href: vault.address(number), "data-note": number }, h("span", { class: "text" }, vault.title(number))))));
      if (from + SOME >= notes.length) return;
      const end = h("li", { class: "more" }, h("button", { class: "entry", onclick: () => go() }, `${reader.number(notes.length - from - SOME)} more`));
      const watch = new IntersectionObserver((seen) => seen.some((one) => one.isIntersecting) && go(), { rootMargin: "600px" });
      const go = () => { watch.disconnect(); if (end.isConnected) { end.remove(); more(from + SOME); } };
      end.go = go;
      into.append(end);
      watch.observe(end);
    };
    more(0);
  };

  const inside = (vault, folder) => {
    const into = h("ul", {});
    for (const one of folder.folders.values()) into.append(item(vault, one));
    list(vault, folder.notes, into);
    return into;
  };

  const item = (vault, folder) => {
    const button = h("button", { class: "entry folder", "aria-expanded": "false", "data-folder": folder.path },
      h("span", { class: "text" }, folder.name), h("span", { class: "many" }, reader.number(folder.many)));
    const made = h("li", {}, button);
    button.addEventListener("click", () => open(vault, folder, button, button.getAttribute("aria-expanded") !== "true"));
    return made;
  };

  const open = (vault, folder, button, wanted) => {
    button.setAttribute("aria-expanded", String(wanted));
    let within = button.nextElementSibling;
    if (wanted && !within) button.after(within = inside(vault, folder));
    if (within) within.hidden = !wanted;
  };

  reader.side = {
    /** Show the vaults, and the folders of the open one. */
    show(vaults, vault) {
      const side = document.querySelector(".side");
      reader.side.fold(true);
      if (side.shown === vault) return;
      side.shown = vault;
      const { box } = reader.all;
      side.replaceChildren(...[
        box && h("a", { class: "back", href: "../index.html" }, box),
        h("p", { class: "vault" }, h("a", { href: vaults.length > 1 ? "#" : vault ? reader.address({ vault: vault.name }) : "#" }, "Obsidian")),
        h("button", { class: "fold", "aria-expanded": "false", onclick: () => reader.side.fold() }, vault ? "Folders" : "Vaults"),
        vault && reader.find.box(vault),
        vaults.length > 1 && h("ul", { class: "vaults" }, vaults.map((one) => h("li", {},
          h("a", { class: "entry", href: reader.address({ vault: one.name }), "aria-current": vault && one.name === vault.name ? "true" : null },
            h("span", { class: "text" }, one.name), h("span", { class: "many" }, reader.number(one.notes)))))),
        vault && reader.lists.of(vault).length > 0 && h("ul", { class: "lists" }, reader.lists.of(vault).map((one) => h("li", {},
          h("a", { class: "entry", href: reader.address({ vault: vault.name, show: one.key }), "data-list": one.key }, h("span", { class: "text" }, one.title), h("span", { class: "many" }, reader.number(one.many)))))),
        vault && Object.assign(inside(vault, vault.tree()), { className: "tree" }),
      ].filter(Boolean));
    },

    /** On a phone, the folders fold away: they are there when one asks for them. */
    fold(away = document.querySelector(".side").classList.contains("open")) {
      const side = document.querySelector(".side");
      side.classList.toggle("open", !away);
      side.querySelector(".fold")?.setAttribute("aria-expanded", String(!away));
      if (!away) side.querySelector("[aria-current=page]")?.scrollIntoView({ block: "nearest" });
    },

    /** Mark the note that is shown, with the folders that lead to it open; or the list. */
    mark(vault, number, list) {
      const side = document.querySelector(".side");
      side.querySelector(":is([data-note], [data-list])[aria-current]")?.removeAttribute("aria-current");
      if (list) side.querySelector(`[data-list=${list.key}]`).setAttribute("aria-current", "page");
      if (number === undefined) return;
      let folder = vault.tree(), at = side.querySelector(".tree");
      for (const part of vault.notes[number].split("/").slice(0, -1)) {
        folder = folder.folders.get(part);
        const button = [...at.children].map((one) => one.firstElementChild).find((one) => one.dataset.folder === folder.path);
        open(vault, folder, button, true);
        at = button.nextElementSibling;
      }
      let entry, more;
      while (!(entry = [...at.children].find((one) => one.firstElementChild.dataset.note === String(number))) && (more = at.querySelector(":scope > .more"))) more.go();
      entry.firstElementChild.setAttribute("aria-current", "page");
      if (entry.offsetParent) entry.scrollIntoView({ block: "nearest" });
    },
  };
}
