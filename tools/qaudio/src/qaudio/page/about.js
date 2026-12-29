// What is known of an artist, an album or a show: the fields and the text of its `about.md`, put where an
// HTML template says (the Rules, section 15).
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;
  const LONG = 700; // letters of a text that is folded
  const SITES = { "wikipedia.org": "Wikipedia", "wikimedia.org": "Wikimedia Commons", "wikidata.org": "Wikidata", "musicbrainz.org": "MusicBrainz" };
  const WEB = /^https?:\/\/\S+$/i;
  const TEXTS = ["text", "notes"]; // the fields that are HTML, made by qaudio

  const has = (value) => (Array.isArray(value) ? value.length > 0 : value !== undefined && value !== null && value !== "");
  const listed = (said) => (said || "").split(/\s+/).filter(Boolean);

  /** A date as people write it; anything else as it is. */
  const plain = (value) => (/^\d{4}-\d\d(-\d\d)?$/.test(value) ? qaudio.day(Number(value.replaceAll("-", "").padEnd(8, "0"))) : typeof value === "object" ? Object.entries(value).map(([name, one]) => `${name}: ${one}`).join(", ") : String(value));

  const site = (address) => {
    const name = new URL(address).hostname.split(".").slice(-2).join(".");
    return SITES[name] ?? name;
  };

  /** A link out of the page opens beside it: the music plays on. */
  const out = (link, address) => {
    for (const [name, value] of Object.entries({ href: address, target: "_blank", rel: "noreferrer" })) link.setAttribute(name, value);
    if (!link.textContent.trim()) link.textContent = site(address);
    return link;
  };

  /** A link that somebody wrote: a web address, or a path from the vault's folder (`base`, seen from the page). When qaudio serves
   * the page, nothing outside its folder is there: a link that leads there is left out. */
  qaudio.elsewhere = (link, base) => {
    if (WEB.test(link)) return link;
    const inside = new URL(base + link, "http://served/inside/").pathname.startsWith("/inside/");
    return inside || qaudio.around ? base + link : null;
  };

  /** What a path to a page about someone is called: after the vault it leads into, when it says one, or after what this one is part of. */
  const called = (store, link, name) => {
    const vault = new URLSearchParams(link.split("#")[1]).get("vault") ?? store.said.back?.name;
    return vault ? `${name} in ${vault}` : `${name}: another page`;
  };

  /** Links to the pages about someone. One that is no web address is named after what the vault is part of. */
  qaudio.elsewheres = (store, name) => {
    const links = store.pages(name).map((link) => out(make("a", {}, WEB.test(link) ? "" : called(store, link, store.names.name[name])), link));
    return links.length > 0 && make("p.quiet.elsewhere", {}, commas(links));
  };

  const shown = (value) => (WEB.test(value) ? out(make("a"), value) : plain(value));
  const commas = (all) => all.flatMap((one, k) => (k ? [", ", one] : [one]));
  const written = (value, one = shown) => commas([value].flat().map(one)).flat();

  /** The template with its fields filled in. `linked(name)`: a link to someone, or their name alone. */
  qaudio.filled = (template, fields, linked = (name) => name) => {
    const held = document.createElement("template");
    held.innerHTML = template;
    const all = (what) => [...held.content.querySelectorAll(`[data-${what}]`)];
    const placed = new Set(["show", "names", "link"].flatMap((what) => all(what).map((one) => one.dataset[what])));
    for (const one of all("if")) if (!listed(one.dataset.if).some((name) => has(fields[name]))) one.remove();
    for (const what of ["show", "names"]) {
      for (const one of all(what)) {
        const name = one.dataset[what];
        if (!has(fields[name])) one.remove();
        else if (TEXTS.includes(name)) one.innerHTML = fields[name];
        else one.replaceChildren(...written(fields[name], what === "names" ? person(linked) : shown));
      }
    }
    for (const one of all("link")) {
      if (WEB.test(fields[one.dataset.link])) out(one, fields[one.dataset.link]);
      else one.remove();
    }
    for (const one of all("more")) {
      const left = new Set([...placed, ...TEXTS, ...listed(one.dataset.leave), "artist", "album", "show"]);
      for (const [name, value] of Object.entries(fields)) {
        if (left.has(name) || !has(value)) continue;
        const more = one.cloneNode(true);
        more.children[0].textContent = name[0].toUpperCase() + name.slice(1).replaceAll("_", " ");
        more.children[1].replaceChildren(...written(value));
        one.before(more);
      }
      one.remove();
    }
    for (const one of held.content.querySelectorAll("dl, p, div")) if (!one.textContent.trim() && !one.querySelector("img, hr")) one.remove();
    return held.content;
  };

  /** `Rui Prado (guitar, 1974–1980)`: the name is a link when they are here. */
  const person = (linked) => (said) => {
    const [, name, more] = /^(.*?)(\s+\([^()]*\))?$/s.exec(String(said));
    return [linked(name), more && make("span.quiet", {}, more)].filter(Boolean);
  };

  /** Long texts begin folded. */
  function fold(said, changed) {
    if (!said || said.textContent.length < LONG) return;
    said.classList.add("folded");
    const button = make("button.link", { type: "button", "aria-expanded": "false", onclick: () => {
      const open = !said.classList.toggle("folded");
      button.setAttribute("aria-expanded", open);
      button.textContent = open ? "Less" : "Read on";
      changed();
    } }, "Read on");
    said.after(button);
  }

  /** Write or change the notes on someone, or on an album, with the service. They are in its `about.md`. */
  qaudio.note = async (page, store, part, place) => {
    const [name, id] = [part === "names" ? store.names.name[place] : store.albums.title[place], store[part].ids[place]];
    const before = (await store.known(part, place))?.written ?? "";
    const said = await qaudio.ask({
      title: `Notes on “${name}”`,
      fields: [{ name: "text", label: "Yours alone: a look-up never changes them. Markdown makes *emphasis*, [links](https://…) and lists.", value: before, long: 10 }],
      button: "Save",
      save: ({ text }) => store.service.ask({ note: { of: [part, id, name], text, before } }),
    });
    if (said) page.follow(true);
  };

  /** What is known, for a page: a block that is filled as soon as it is read. `part`: "names" or "albums". */
  qaudio.about = (page, store, part, place) => {
    const block = make("section.known", { hidden: true, "aria-label": "About" });
    const show = (said) => {
      if (!said) return;
      const linked = (name) => {
        const one = store.named(name);
        return one >= 0 ? page.links(store, [one])[0] : name;
      };
      block.replaceChildren(qaudio.filled(store.said.templates[said.kind], { ...said.fields, text: said.text, notes: said.notes }, linked));
      if (store.service && said.written) block.querySelector(".own")?.append(make("button.link", { type: "button", onclick: () => qaudio.note(page, store, part, place) }, "Change"));
      fold(block.querySelector(".text"), () => page.place());
      block.classList.toggle("alone", !block.querySelector(".said"));
      block.hidden = !block.textContent.trim();
    };
    const said = store.known(part, place);
    if (said instanceof Promise) said.then((one) => (show(one), block.isConnected && page.place()));
    else show(said);
    return block;
  };
})(typeof window === "undefined" ? globalThis : window);
