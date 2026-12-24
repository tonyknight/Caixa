// The panel on the right: what is known about the chosen photo. Any value the query knows is a link to
// the photos that share it.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const { make } = qfoto;
  const FULL = ".qfoto/gallery/data/full";
  const KEPT = 12; // pieces of a hundred photos

  /** The full metadata of photos, fetched a hundred at a time. */
  class Full {
    constructor(store, said) {
      Object.assign(this, { store, each: said.full });
      this.pieces = new Map(); // number -> a promise of its photos
    }
    async of(row) {
      const id = this.store.id[row];
      const number = Math.floor(id / this.each);
      let piece = this.pieces.get(number);
      this.pieces.delete(number);
      piece ??= qfoto.load(`${FULL}/${number}.js`, `full ${number}`);
      this.pieces.set(number, piece);
      if (this.pieces.size > KEPT) this.pieces.delete(this.pieces.keys().next().value);
      try {
        return (await piece)[id];
      } catch (error) {
        this.pieces.delete(number); // so that it can be tried again
        throw error;
      }
    }
  }

  class Info {
    /** `link(parts)` and `add(part)` as for the left panel; `albums(row)` says which a photo is in;
     * `put(row)`, where albums can be changed, puts it in one. */
    constructor(store, trees, full, { link, add, albums, put }) {
      Object.assign(this, { store, trees, full, link, add, albums, put });
      this.row = -1;
      this.element = make("aside.right", { "aria-label": "About the photo" });
      this.element.addEventListener("click", (event) => {
        const to = event.target.closest("a");
        if (!to?.narrows || !(event.metaKey || event.ctrlKey)) return;
        event.preventDefault();
        this.add(to.narrows);
      });
      this.nothing();
    }

    nothing() {
      this.element.replaceChildren(make("p.hint", {}, "Choose a photo to see what is known about it. Two clicks, or Enter, open it."));
    }

    /** Show a photo. What is not on the screen is not worked out: it is shown when the panel is. */
    async show(row = this.row) {
      this.row = row;
      if (!this.element.isConnected || this.element.hidden) return (this.stale = true);
      this.stale = false;
      if (row < 0) return this.nothing();
      let photo;
      try {
        photo = await this.full.of(row);
      } catch (error) {
        if (row === this.row) this.element.replaceChildren(make("p.hint", { role: "alert" }, error.message));
        return;
      }
      if (row !== this.row) return; // another was chosen meanwhile
      const value = (field, levels) => {
        const tree = this.trees.get(field);
        const at = tree.find(levels);
        return at === undefined ? qfoto.query.nested(levels, true) : tree.value(at);
      };
      this.element.replaceChildren(...(photo ? this.sections(qfoto.about({ ...photo, people: this.store.persons.each(photo.people ?? []), albums: this.albums(row) }, value)) : [make("p.hint", {}, "Nothing is known about this photo.")]), ...this.links(row));
      this.element.scrollTop = 0;
      const where = this.element.querySelector(".is-position");
      if (where) {
        where.parentNode.before(this.small.element);
        this.small.show(photo.cx_latitude, photo.cx_longitude);
      }
    }

    sections(sections) {
      return sections.map(({ title, lines }) => {
        const inside = lines.map((line) => this.line(line));
        if (title === null) return make("section.words", {}, inside);
        if (title !== "More") return make("section", {}, make("h2", {}, title), make("dl", {}, inside));
        return make("details", { open: qfoto.remember("more") === true, ontoggle: (event) => qfoto.remember("more", event.target.open) },
          make("summary", {}, title), make("dl", {}, inside));
      });
    }

    line({ label, values, note, others }) {
      const said = values.map((value) =>
        value.levels ? make("span.path", {}, value.levels.flatMap((level, k) => [k ? make("i", {}, "›") : null, this.value(level)])) : this.value(value));
      const many = label === "people" || label === "tags" || label === "place" || label === "albums";
      const more = [note ? make("small", {}, note) : null, others ? this.others(label, others) : null];
      if (label === "caption" || label === "headline") return make(`p.${label}`, { "aria-label": label }, said, more);
      return make("div", { class: `is-${label.replace(/ /g, "-")}` }, make("dt", {}, label), make("dd", { class: many ? "many" : null }, said, more));
    }

    value({ text, part, title, link: page, as }) {
      if (!part) return make("span", { title }, text);
      const written = as?.length ? ` (here as ${as.join(", ")})` : "";
      const link = make("a", { href: this.link([part]), title: `Photos with ${qfoto.query.writePart(part)}${written}` }, text);
      link.narrows = part;
      const beside = page && qfoto.pageOf(text, page);
      return beside ? make("span.with-page", {}, link, beside) : link;
    }

    /** What other sources said, where they disagreed. */
    others(label, { chosen, list }) {
      return make("details.others", {}, make("summary", {}, list.length === 1 ? "Another source disagrees" : "Other sources disagree"),
        chosen ? make("p", {}, `Shown: ${chosen}`) : null,
        make("ul", {}, list.map(({ text, from }) => make("li", {}, make("b", {}, text), ` ${from}`))));
    }

    links(row) {
      const page = root.location.href.split("#")[0];
      const lasting = `${page}#photo=${this.store.mark(row)}`;
      const copy = make("button.button", { type: "button", title: "A link that lasts, also when the photo is edited or renamed" }, "Copy link");
      copy.addEventListener("click", async () => {
        try {
          await root.navigator.clipboard.writeText(lasting);
          copy.textContent = "Copied";
        } catch (error) {
          root.prompt("The link to this photo:", lasting);
        }
        setTimeout(() => (copy.textContent = "Copy link"), 1500);
      });
      return [make("p.links", {}, make("a.button", { href: qfoto.address(this.store.path(row)), target: "_blank", rel: "noopener" }, "Open the file"), copy, this.put && make("button.button", { type: "button", onclick: () => this.put(row) }, "Add to an album…"))];
    }
  }

  Object.assign(qfoto, { Full, Info });
})(typeof window === "undefined" ? globalThis : window);
