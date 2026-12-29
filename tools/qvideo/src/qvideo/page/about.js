// What is known of an artist: the fields and the text of their `about.md`, put where an HTML template says (Rules, section 16).
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;
  const LONG = 700; // letters of a text that is folded
  const SITES = { "wikipedia.org": "Wikipedia", "wikimedia.org": "Wikimedia Commons", "wikidata.org": "Wikidata", "musicbrainz.org": "MusicBrainz" };
  const WEB = /^https?:\/\/\S+$/i;
  const TEXTS = ["text", "notes"]; // the fields that are HTML, made by qvideo

  const has = (value) => (Array.isArray(value) ? value.length > 0 : value !== undefined && value !== null && value !== "");
  const listed = (said) => (said || "").split(/\s+/).filter(Boolean);

  /** A date as people write it; anything else as it is. */
  const plain = (value) => (/^\d{4}-\d\d(-\d\d)?$/.test(value) ? qvideo.day(Number(value.replaceAll("-", "").padEnd(8, "0"))) : typeof value === "object" ? Object.entries(value).map(([name, one]) => `${name}: ${one}`).join(", ") : String(value));

  const site = (address) => {
    const name = new URL(address).hostname.split(".").slice(-2).join(".");
    return SITES[name] ?? name;
  };

  /** A link out of the page opens beside it: the page stays. */
  const out = (link, address) => {
    for (const [name, value] of Object.entries({ href: address, target: "_blank", rel: "noreferrer" })) link.setAttribute(name, value);
    if (!link.textContent.trim()) link.textContent = site(address);
    return link;
  };

  /** A link that somebody wrote: a web address, or a path from the vault's folder (`base`, seen from the page). When qvideo serves
   * the page, nothing outside its folder is there: a link that leads there is left out. */
  qvideo.elsewhere = (link, base) => {
    if (WEB.test(link)) return link;
    const inside = new URL(base + link, "http://served/inside/").pathname.startsWith("/inside/");
    return inside || qvideo.around ? base + link : null;
  };

  /** What a path to a page about someone is called: after the vault it leads into, when it says one, or after what this one is part of. */
  const called = (store, link, name) => {
    const vault = new URLSearchParams(link.split("#")[1]).get("vault") ?? store.said.back?.name;
    return vault ? `${name} in ${vault}` : `${name}: another page`;
  };

  /** Links to the pages about someone (`links`), whose name is `name`. One that is no web address is named after them. */
  qvideo.elsewheres = (store, links, name) => {
    const all = (links ?? []).map((link) => [link, qvideo.elsewhere(link, store.base)]).filter(([, address]) => address);
    return all.length > 0 && make("p.quiet.elsewhere", {}, commas(all.map(([link, address]) => out(make("a", {}, WEB.test(link) ? "" : called(store, link, name)), address))));
  };

  const shown = (value) => (WEB.test(value) ? out(make("a"), value) : plain(value));
  const commas = (all) => all.flatMap((one, k) => (k ? [", ", one] : [one]));
  const written = (value, one = shown) => commas([value].flat().map(one)).flat();

  /** The template with its fields filled in. `linked(name)`: a link to someone, or their name alone. */
  qvideo.filled = (template, fields, linked = (name) => name) => {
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
      const left = new Set([...placed, ...TEXTS, ...listed(one.dataset.leave), "artist"]);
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

  /** What is known of an artist, for their page: a block that is filled as soon as it is read. */
  qvideo.about = (page, store, name) => {
    const block = make("section.known", { hidden: true, "aria-label": "About" });
    const linked = (said) => {
      const one = store.named(said);
      return one >= 0 ? page.artistLink(store, one) : said;
    };
    const show = (said) => {
      if (!said) return;
      block.replaceChildren(qvideo.filled(store.said.template, { ...said.fields, text: said.text, notes: said.notes }, linked));
      fold(block.querySelector(".text"), () => page.place());
      block.classList.toggle("alone", !block.querySelector(".said"));
      block.hidden = !block.textContent.trim();
    };
    const said = store.known(name);
    if (said instanceof Promise) said.then((one) => (show(one), block.isConnected && page.place()));
    else show(said);
    return block;
  };
})(typeof window === "undefined" ? globalThis : window);
