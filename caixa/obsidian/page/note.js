// A note in the middle: its folder, its name, when it was written, and what it says. Its text was cleaned when it was drawn; here
// its links get to know where they lead, and the notes that are shown in it are put in their places.
"use strict";

{
  const { h } = reader;
  const UNWRITTEN = -1, FILE = -2;
  const DEEP = 3, MOST = 200; // notes that are shown in each other, and in one note in all

  /** A link to a place that a note has, or what stands in place of it. `words`: what it says. */
  const way = (vault, lead, ...words) => {
    if (lead[0] === FILE) return h("span", { class: "absent" }, ...words, " (not in the box)");
    const person = lead[0] === UNWRITTEN && vault.person(lead[1]);
    if (person) return h("a", { class: "person", href: person.href, title: `The page of ${person.name} in the box` }, ...words);
    if (lead[0] === UNWRITTEN) return h("span", { class: "unwritten", title: "This note was never written" }, ...words);
    return h("a", { class: "to", href: vault.address(lead[0], lead[1]) }, ...words);
  };

  const outside = (link) => {
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.classList.add("out");
    return link;
  };

  /** Give the links of a note's text their ways. `content` holds the text of the note `number`, or a part of it. */
  const dress = (vault, number, note, content) => {
    for (const link of content.querySelectorAll("a[data-link]")) {
      const lead = note.links[Number(link.dataset.link)];
      if (lead === undefined) { link.replaceWith(link.textContent); continue; }
      const made = way(vault, lead, ...link.childNodes);
      if (lead[0] >= 0 && link.dataset.embed !== undefined) made.embed = lead;
      link.replaceWith(made);
    }
    content.querySelectorAll("a[href^='http'], a[href^='mailto:']").forEach(outside);
    for (const link of content.querySelectorAll("a[data-tag]")) link.href = reader.find.address(vault, "tag", link.dataset.tag);
    for (const link of content.querySelectorAll("a[data-to]")) {
      if (!within(content, link.dataset.to)) { link.href = vault.address(number, link.dataset.to, note.on); continue; } // (it is in another part)
      link.href = "#";
      link.addEventListener("click", (event) => { event.preventDefault(); reader.note.go(content, link.dataset.to); });
    }
    for (const table of content.querySelectorAll("table")) {
      const wide = h("div", { class: "wide" });
      table.replaceWith(wide);
      wide.append(table);
    }
  };

  /** The place of this name in a note's own text, and not in one that is shown in it. */
  const within = (content, place) =>
    [...content.querySelectorAll(`[data-place~="${CSS.escape(place)}"]`)].find((one) => one.closest("[data-text]") === content);

  const level = (one) => (/^H[1-6]$/.test(one.tagName) ? Number(one.tagName[1]) : 7);

  /** Leave of a text only the part that is asked for: a heading with what is under it, or a block. */
  const part = (content, place) => {
    const there = place && within(content, place);
    if (!there) return;
    const kept = [there];
    if (level(there) < 7) for (let next = there.nextElementSibling; next && level(next) > level(there) && !next.matches(".footnotes"); next = next.nextElementSibling) kept.push(next);
    if (there.tagName !== "LI") return content.replaceChildren(...kept);
    const list = there.parentElement.cloneNode(false);
    if (list.tagName === "OL") list.start = (there.parentElement.start || 1) + [...there.parentElement.children].indexOf(there);
    list.append(there);
    content.replaceChildren(list);
  };

  const text = (note) => {
    const content = h("div", { class: "content", "data-text": true });
    content.innerHTML = note.html; // (cleaned by `drawing.clean`; nothing in it can run)
    return content;
  };

  /** Put the notes that are shown in this one in the places of their links. `chain`: the notes it is shown in, itself the last.
   * `left` says how many more there can be. */
  const embed = async (vault, content, chain, left) => {
    if (chain.length > DEEP) return;
    const links = [...content.querySelectorAll("a.to")].filter((link) => link.embed && !chain.includes(link.embed[0]) && left.many-- > 0);
    await Promise.all(links.map(async (link) => {
      const [number, place] = link.embed;
      const note = await vault.note(number).catch(() => null); // (then the link stays)
      if (!note) return;
      const shown = text(note);
      part(shown, place);
      dress(vault, number, note, shown);
      await embed(vault, shown, [...chain, number], left);
      const heading = place.startsWith("h") && note.headings[Number(place.slice(1))]?.[1];
      const name = [vault.title(number), heading].filter(Boolean).join(" \u203a ");
      link.replaceWith(h("section", { class: "embed", "aria-label": name }, h("p", { class: "from" }, h("a", { href: vault.address(number, place) }, name)), shown));
    }));
    for (const line of new Set([...content.querySelectorAll("p > .embed")].map((one) => one.parentElement)))
      if ([...line.childNodes].every((one) => one.nodeName === "BR" || one.className === "embed" || (one.nodeType === 3 && !one.data.trim())))
        line.replaceWith(...line.querySelectorAll(":scope > .embed"));
  };

  reader.note = {
    way,
    outside,

    /** Bring a place of a note into view: a heading, a block, a footnote. */
    go(content, place) {
      const there = place && within(content, place);
      if (!there) return false;
      for (let up = there; up && up !== content; up = up.parentElement) if (up.tagName === "DETAILS") up.open = true;
      there.scrollIntoView({ block: "start" });
      there.classList.remove("found");
      void there.offsetWidth; // (so that the mark is seen again)
      there.classList.add("found");
      return true;
    },

    /** The note as it is shown. */
    async make(vault, number, note) {
      const title = vault.title(number), folder = vault.folder(number), written = vault.written[number], person = vault.person(title);
      const content = text(note);
      dress(vault, number, note, content);
      const first = content.firstElementChild;
      const same = first?.tagName === "H1" && reader.folded(first.textContent.trim()) === reader.folded(title);
      await embed(vault, content, [number], { many: MOST });
      await reader.figures(content);
      return h("article", { class: "note" },
        folder && h("p", { class: "crumbs" }, folder.split("/").join(" \u203a ")),
        h("h1", { class: same ? "title same" : "title" }, title),
        h("p", { class: "said" }, ...[
          note.on && h("span", { class: "gone" }, `As it was on ${reader.day(note.on)}`),
          note.on && h("a", { href: vault.address(number) }, "As it is now"),
          !note.on && written && h("span", { title: vault.weak.has(number) ? "The date of its file" : null }, `${reader.day(written)}${note.time ? `, ${note.time}` : ""}`),
          vault.gone.has(number) && h("span", { class: "gone" }, "no longer in the vault"),
          person && h("a", { class: "person", href: person.href }, `The page of ${person.name}`),
          ...note.tags.map((tag) => h("a", { class: "tag", href: reader.find.address(vault, "tag", tag) }, `#${tag}`)),
        ].filter(Boolean)),
        content);
    },
  };
}
