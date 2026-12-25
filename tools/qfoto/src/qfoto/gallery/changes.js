// Making and changing smart albums, albums and folders, where `qfoto serve` takes changes. Each change
// is asked of the server, which answers with all there are then: the page never guesses.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const { make } = qfoto;
  const CALLED = { smart: "smart album", album: "album", folder: "folder" };
  const photos = (n) => (n === 1 ? "1 photo" : `${qfoto.number(n)} photos`);

  /** A small window with a form. What is asked for is done when the form is sent; what goes wrong is
   * said in it, and it stays. */
  class Window {
    constructor(title, inside, { does, label, others = [] }) {
      this.wrong = make("p.bad", { role: "alert", hidden: true });
      this.sends = label && make("button.button.main", { type: "submit" }, label);
      this.form = make("form", { novalidate: true, onsubmit: (event) => (event.preventDefault(), this.work(does)) },
        make("h2", {}, title), inside, this.wrong,
        make("div.buttons", {}, this.sends, make("button.button", { type: "button", onclick: () => this.close() }, "Cancel"), others));
      this.element = make("dialog.window", { "aria-label": title, onclose: () => this.element.remove() }, this.form);
      // A click beside the window closes it. (One that only ends there, as when selecting text, does not.)
      this.element.addEventListener("mousedown", (event) => event.target === this.element && this.close());
      root.document.body.append(this.element);
      this.element.showModal();
    }

    close() {
      this.element.close();
    }

    async work(does) {
      if (this.working) return;
      this.working = true;
      try {
        await does();
        this.close();
      } catch (error) {
        this.wrong.textContent = error.message;
        this.wrong.hidden = false;
      }
      this.working = false;
    }
  }

  class Changes {
    constructor(gallery) {
      this.gallery = gallery;
    }

    /** Have a change made. The gallery then shows what there is. */
    async ask(asked) {
      let said;
      try {
        const answer = await root.fetch(qfoto.changes, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(asked) });
        said = await answer.json();
      } catch (error) {
        throw new Error("qfoto does not answer. Is “qfoto serve” still running?");
      }
      if (said.wrong) throw new Error(said.wrong);
      this.gallery.changed(said);
      return said;
    }

    // --- making, changing, removing ---

    /** Keep the query shown now as a smart album. */
    save() {
      const { parts } = this.gallery;
      const name = parts.filter(({ not }) => !not).map(({ values }) => values.join(" or ")).join(", ");
      this.form("Save as a smart album", { kind: "smart", name, query: qfoto.query.write(parts) }, async (said) => {
        await this.ask({ do: "make", kind: "smart", ...said });
        this.gallery.say(`Saved as “${said.name}”`);
      });
    }

    /** Make an album or a folder. */
    make() {
      const rows = this.gallery.grid.picked;
      const which = ["album", "folder"].map((kind, k) => make("label", {}, make("input", { type: "radio", name: "kind", value: kind, checked: !k }), kind === "album" ? "An album" : "A folder, for albums and smart albums"));
      const withThem = rows.size > 0 && make("input", { type: "checkbox", checked: true });
      const more = [make("div.choice", { role: "radiogroup", "aria-label": "What to make" }, which), withThem && make("label.choice", {}, withThem, `With the ${photos(rows.size)} selected`)];
      this.form("New album", { kind: "album" }, async (said) => {
        const kind = which[1].firstChild.checked ? "folder" : "album";
        const with_ = kind === "album" && withThem?.checked;
        await this.ask({ do: "make", kind, ...said, ...(with_ && { photos: this.ids(rows) }) });
        if (with_) this.gallery.grid.select([]);
        this.gallery.say(`Made the ${kind} “${said.name}”`);
      }, more);
    }

    /** Change one that is there, or remove it; `kind` is the section of the panel it is in. */
    change(one, kind) {
      const { albums } = this.gallery;
      const folder = this.holder(one);
      this.form(`Change the ${CALLED[one.kind]}`, { ...one, folder, section: kind }, async (said, place) => {
        const changed = Object.fromEntries(["name", "about", "query"].filter((name) => name in said && said[name] !== (one[name] ?? "")).map((name) => [name, said[name]]));
        if (place !== null) Object.assign(changed, { folder: said.folder, place });
        if (Object.keys(changed).length) await this.ask({ do: "change", one: [one.kind, one.id], ...changed });
      }, [], () => {
        const what = { smart: "The photos it finds stay.", album: `The ${photos(albums.rows.get(one.id)?.length ?? 0)} in it stay in the library.`, folder: "What is in it moves to the top level." }[one.kind];
        new Window(`Remove the ${CALLED[one.kind]} “${one.name}”?`, make("p", {}, what), { label: "Remove", does: async () => {
          await this.ask({ do: "remove", one: [one.kind, one.id] });
          this.gallery.grid.focus();
          this.gallery.say(`Removed “${one.name}”`);
        } });
      });
    }

    /** The form for one. `does(said, place)` gets what is written; `place` is null when it stays. */
    form(title, one, does, more = [], remove = null) {
      const { albums } = this.gallery;
      const line = (label, field) => make("label.line", {}, make("span", {}, label), field);
      const name = make("input", { type: "text", value: one.name ?? "", autocomplete: "off", maxlength: "200" });
      const query = one.kind === "smart" && make("input", { type: "text", value: one.query, autocomplete: "off", autocapitalize: "off", spellcheck: "false" });
      const about = make("textarea", { rows: "2" }, one.about ?? "");
      const now = qfoto.query.write(this.gallery.parts);
      const use = query && remove && now && now !== one.query && make("button.button.use", { type: "button", onclick: () => (query.value = now) }, "Use what is shown now");
      const folders = [...this.folders(albums.list, [], one)];
      const folder = make("select", {}, make("option", { value: "" }, "None"), folders.map(({ id, path }) => make("option", { value: String(id) }, path.join(" › "))));
      folder.value = one.folder ?? "";
      const into = () => (folder.value ? Number(folder.value) : null);
      const place = remove && make("select");
      const places = () => {
        const others = this.inside(into()).filter((other) => !(other.kind === one.kind && other.id === one.id));
        const seen = others.map((other, k) => [other, k + 1]).filter(([other]) => one.kind === "folder" || albums.only(one.section, [other]).length);
        place.replaceChildren(make("option", { value: "0" }, "First"), ...seen.map(([other, k]) => make("option", { value: String(k) }, `After ${other.name}`)));
        const own = into() === (one.folder ?? null) ? this.inside(into()).findIndex((other) => other.kind === one.kind && other.id === one.id) : Infinity;
        place.value = String(Math.max(0, ...seen.map(([, k]) => k).filter((k) => k <= own)));
        return place.value;
      };
      let was = place && places();
      if (place) folder.addEventListener("change", () => (places(), (was = null)));
      const window = new Window(title, [
        more, line("Name", name), query && line("Query", query), use, line("Description", about),
        folders.length > 0 && line("In the folder", folder), place && (place.length > 1 || folders.length > 0) && line("Its place", place),
      ].flat(), {
        label: remove ? "Save" : one.kind === "smart" ? "Save" : "Make",
        does: () => {
          const said = { name: name.value.trim().replace(/\s+/g, " "), about: about.value.trim(), folder: into() };
          if (!said.name) throw (name.focus(), new Error("It needs a name."));
          if (query) said.query = this.readable(query);
          return does(said, place && place.value !== was ? Number(place.value) : null);
        },
        others: remove ? [make("button.button.remove", { type: "button", onclick: () => (window.close(), remove()) }, "Remove…")] : [],
      });
      name.select();
    }

    /** The query written in a field; an error that says why when it cannot be read. */
    readable(field) {
      const text = field.value.trim();
      try {
        if (qfoto.query.parse(text).length) return text;
      } catch (error) {
        field.focus();
        throw new Error(`${text.slice(error.from, error.to).trim() || "The query"}: ${error.message}`);
      }
      field.focus();
      throw new Error("A smart album needs a query, such as: person:\"Ana Silva\" date:2019");
    }

    /** All folders with their paths, but not this one and those in it. */
    *folders(list, above, without) {
      for (const one of list) {
        if (one.kind !== "folder" || (without.kind === "folder" && without.id === one.id)) continue;
        const path = [...above, one.name];
        yield { id: one.id, path, holds: one.holds };
        yield* this.folders(one.holds, path, without);
      }
    }

    /** What a folder holds, or the top level. */
    inside(folder) {
      const { list } = this.gallery.albums;
      return folder === null ? list : [...this.folders(list, [], {})].find(({ id }) => id === folder).holds;
    }

    /** The folder this one is in; null for the top level. */
    holder(one) {
      return [...this.folders(this.gallery.albums.list, [], {})].find(({ holds }) => holds.some(({ kind, id }) => kind === one.kind && id === one.id))?.id ?? null;
    }

    // --- photos in albums ---

    ids(rows) {
      return [...rows].map((row) => this.gallery.store.id[row]);
    }

    /** Put these photos in an album, one that is there or a new one: its name is typed or chosen. */
    put(rows) {
      const { gallery } = this;
      const all = gallery.albums.albums();
      rows = [...rows];
      const input = make("input", { type: "text", autocomplete: "off", maxlength: "200", oninput: () => list(), "aria-label": "Find an album, or name a new one", placeholder: all.length ? "Find an album, or name a new one" : "The name of a new album" });
      const found = make("ul.found");
      let choices = [];
      const into = async (album) => {
        const said = await this.ask({ do: "put in", one: ["album", album.id], photos: this.ids(rows) });
        gallery.grid.select([]);
        const already = rows.length - said.number;
        gallery.say(`${photos(said.number)} added to “${album.name}”${already ? `, ${qfoto.number(already)} already in it` : ""}`, album.id);
      };
      const anew = async (name) => {
        const said = await this.ask({ do: "make", kind: "album", name, photos: this.ids(rows) });
        gallery.grid.select([]);
        gallery.say(`${photos(rows.length)} in the new album “${name}”`, said.made[1]);
      };
      const list = () => {
        const name = input.value.trim().replace(/\s+/g, " ");
        const wanted = qfoto.fold(name);
        const fits = all.filter(({ path }) => qfoto.fold(path.join(" ")).includes(wanted));
        choices = fits.map((album) => [() => into(album), album.path.join(" › "), qfoto.number(gallery.albums.rows.get(album.id).length)]);
        if (name && !all.some(({ path }) => path.length === 1 && qfoto.fold(path[0]) === wanted)) choices.push([() => anew(name), `New album “${name}”`]);
        found.classList.toggle("typed", name !== "");
        found.replaceChildren(...choices.map(([does, text, n]) => make("li", {}, make("button", { type: "button", onclick: () => window.work(does) }, make("span.name", {}, text), n && make("span.n", {}, n)))));
      };
      const window = new Window(`Add ${photos(rows.length)} to an album`, [input, found], {
        does: () => {
          // Enter takes the first, once something was typed.
          if (choices.length && (input.value.trim() || choices.length === 1)) return choices[0][0]();
          throw new Error(all.length ? "Choose an album, or type a name for a new one." : "Type a name for a new album.");
        },
      });
      list();
      input.focus();
    }

    /** Take these photos out of an album. */
    async take(album, rows) {
      try {
        const { number } = await this.ask({ do: "take out", one: ["album", album.id], photos: this.ids(rows) });
        this.gallery.grid.select([]);
        this.gallery.say(`${photos(number)} taken out of “${album.name}”`);
      } catch (error) {
        this.gallery.say(error.message);
      }
    }
  }

  qfoto.Changes = Changes;
})(window);
