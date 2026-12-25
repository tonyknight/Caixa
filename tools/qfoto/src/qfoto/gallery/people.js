// Which names are one person, where the library's people file says so: the name to show for each name in
// the photos, every other name, and the person's own page. Without the file, names are as the photos
// have them.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});

  class People {
    /** `said`: `{ back: { name, link }, people: [{ name, names, link }] }`, as `index.py` writes it. */
    constructor(said) {
      this.back = said?.back;
      this.known = new Map(); // a name as it is compared -> the person
      this.sameAs = new Map(); // and -> all the names of that person, as they are compared
      for (const one of said?.people ?? []) {
        const keys = new Set([one.name, ...one.names].map(qfoto.same));
        for (const key of keys) {
          this.known.set(key, one);
          this.sameAs.set(key, keys);
        }
      }
    }

    of(name) {
      return this.known.get(qfoto.same(name));
    }

    /** The name to show for a name in the photos. */
    name(name) {
      return this.of(name)?.name ?? name;
    }

    /** What else the photos call this person. */
    others(name) {
      const one = this.of(name);
      return one ? one.names.filter((other) => qfoto.same(other) !== qfoto.same(one.name)) : [];
    }

    /** The people of one photo, each once: `{ name, link, written }`, with the names as written there. */
    each(names) {
      const found = new Map();
      for (const written of names) {
        const name = this.name(written);
        if (!found.has(name)) found.set(name, { name, link: this.of(written)?.link, written: [] });
        found.get(name).written.push(written);
      }
      return [...found.values()];
    }
  }

  /** Where a link of the people file leads from here; nothing where it cannot. `qfoto serve` serves the
   * photos and nothing beside them, so there only a web address leads anywhere. */
  qfoto.reach = (link) => (link && (/^https?:/i.test(link) || !qfoto.served) ? link : undefined);

  /** The link to a person's own page, beside an entry or a name; nothing when there is none. */
  qfoto.pageOf = (name, link, key) => {
    const href = qfoto.reach(link);
    if (!href) return null;
    const label = `The page of ${name}`;
    return qfoto.make("a.beside", { href, title: label, "aria-label": label, "data-key": key, rel: "noreferrer" }, "↗");
  };

  qfoto.People = People;
})(typeof window === "undefined" ? globalThis : window);
