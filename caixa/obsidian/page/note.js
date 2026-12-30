// A note in the middle: its folder, its name, when it was written, and what it says. Its text was cleaned when it was drawn; here
// its links get to know where they lead.
"use strict";

{
  const { h } = reader;
  const UNWRITTEN = -1, FILE = -2;

  /** Give the links of a note's text their ways. `content` holds the text of the note `number`. */
  const dress = (vault, number, note, content) => {
    for (const link of content.querySelectorAll("a[data-link]")) {
      const lead = note.links[Number(link.dataset.link)];
      const words = link.textContent;
      if (lead === undefined) link.replaceWith(words);
      else if (lead[0] === FILE) link.replaceWith(h("span", { class: "absent" }, `${words} (not in the box)`));
      else if (lead[0] === UNWRITTEN) link.replaceWith(h("span", { class: "unwritten", title: "This note was never written" }, ...link.childNodes));
      else {
        link.href = vault.address(lead[0], lead[1]);
        link.classList.add("to");
      }
    }
    for (const link of content.querySelectorAll("a[href^='http'], a[href^='mailto:']")) {
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.classList.add("out");
    }
    for (const link of content.querySelectorAll("a[data-to]")) {
      link.href = "#";
      link.addEventListener("click", (event) => { event.preventDefault(); reader.note.go(content, link.dataset.to); });
    }
    for (const table of content.querySelectorAll("table")) {
      const wide = h("div", { class: "wide" });
      table.replaceWith(wide);
      wide.append(table);
    }
  };

  reader.note = {
    dress,

    /** Bring a place of a note into view: a heading, a block, a footnote. */
    go(content, place) {
      const there = place && content.querySelector(`[data-place~="${CSS.escape(place)}"]`);
      if (!there) return false;
      for (let up = there; up && up !== content; up = up.parentElement) if (up.tagName === "DETAILS") up.open = true;
      there.scrollIntoView({ block: "start" });
      there.classList.remove("found");
      void there.offsetWidth; // (so that the mark is seen again)
      there.classList.add("found");
      return true;
    },

    /** The note as it is shown. */
    make(vault, number, note) {
      const title = vault.title(number), folder = vault.folder(number), written = vault.written[number];
      const content = h("div", { class: "content" });
      content.innerHTML = note.html; // (cleaned by `drawing.clean`; nothing in it can run)
      dress(vault, number, note, content);
      const first = content.firstElementChild;
      const same = first?.tagName === "H1" && reader.folded(first.textContent.trim()) === reader.folded(title);
      return h("article", { class: "note" },
        folder && h("p", { class: "crumbs" }, folder.split("/").join(" \u203a ")),
        h("h1", { class: same ? "title same" : "title" }, title),
        h("p", { class: "said" }, ...[
          written && h("span", { title: vault.weak.has(number) ? "The date of its file" : null }, `${reader.day(written)}${note.time ? `, ${note.time}` : ""}`),
          vault.gone.has(number) && h("span", { class: "gone" }, "no longer in the vault"),
          ...note.tags.map((tag) => h("span", { class: "tag" }, `#${tag}`)),
        ].filter(Boolean)),
        content);
    },
  };
}
