// The search box: each part of the query a tag that can be taken away or changed, and room to write
// more. While one types, what is called so stands beneath it: Enter opens or plays the first.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;

  class Box {
    /** `search(text)` shows what a query finds; `take(one)` opens or plays a suggestion; `picture(one)`
     * is its picture. */
    constructor({ search, take, picture }) {
      Object.assign(this, { search, open: take, picture });
      this.suggestions = null; // until everything is read
      this.parts = [];
      this.listed = [];
      this.at = -1; // the suggestion that is marked
      this.said = "";
      this.where = "Search";
      this.tags = make("span.tags");
      this.input = make("input", {
        type: "text", role: "combobox", placeholder: "Search", "aria-label": "Search", "aria-expanded": "false", "aria-controls": "suggestions",
        "aria-autocomplete": "list", autocomplete: "off", autocapitalize: "off", spellcheck: "false",
      });
      this.clear = make("button.clear", { type: "button", "aria-label": "Clear the search", title: "Clear", hidden: true, onclick: () => this.remove() }, "×");
      this.field = make("div.field", {}, qaudio.icon("search"), this.tags, this.input, this.clear);
      this.list = make("ul.suggestions", { id: "suggestions", role: "listbox", "aria-label": "Suggestions", hidden: true });
      this.wrong = make("p.wrong", { role: "status", hidden: true });
      this.element = make("div.search", { role: "search" }, this.field, this.list, this.wrong);
      this.input.addEventListener("input", () => (this.say(null), this.suggest()));
      this.input.addEventListener("keydown", (event) => this.key(event));
      this.input.addEventListener("focus", () => this.suggest());
      this.input.addEventListener("click", () => this.list.hidden && this.suggest());
      this.input.addEventListener("blur", () => this.close());
      this.field.addEventListener("mousedown", (event) => {
        if (event.target.closest("button, input")) return;
        event.preventDefault();
        this.input.focus();
      });
      // (`mousedown` would take the place of writing away from the box)
      this.list.addEventListener("mousedown", (event) => event.preventDefault());
      this.list.addEventListener("click", (event) => {
        const chosen = event.target.closest("[role=option]");
        if (chosen) this.take(this.listed[Number(chosen.id.split("-")[1])]);
      });
    }

    /** Show the query of the address. */
    show(text = "") {
      if (text === this.said) return;
      this.said = text;
      try {
        this.parts = text ? qaudio.query.parse(text) : [];
        this.input.value = "";
        this.say(null);
      } catch (error) {
        this.parts = [];
        this.input.value = text;
        this.say(error, text);
      }
      this.draw();
      this.close();
    }

    draw() {
      this.tags.replaceChildren(
        ...this.parts.map((part, k) => {
          const text = qaudio.query.writePart(part);
          const [field, value] = part.field ? [`${part.field}: `, part.values.join(" or ")] : ["", text.replace(/^-/, "")];
          return make(`span.tag${part.not ? ".not" : ""}`, {},
            make("button.change", { type: "button", title: `Change ${text}`, onclick: () => this.edit(k) }, part.not && make("i", {}, "not "), field && make("span.quiet", {}, field), value),
            make("button.gone", { type: "button", "aria-label": `Remove ${text}`, title: "Remove", onclick: () => this.remove(k) }, "×"));
        }),
      );
      this.ends();
      this.input.placeholder = this.parts.length ? "" : this.where;
      requestAnimationFrame(() => (this.field.scrollLeft = 1e6)); // (asked for now, it would lay out the page once more)
    }

    ends() {
      this.clear.hidden = !this.parts.length && !this.input.value;
    }

    // --- changing it ---

    /** Take away one part, or all of them. */
    remove(k) {
      if (k === undefined) {
        this.parts = [];
        this.input.value = "";
      } else this.parts.splice(k, 1);
      this.say(null);
      this.draw();
      this.tell();
      this.input.focus();
    }

    /** Put a part back where it can be written. */
    edit(k) {
      if (!this.finish()) return;
      const [part] = this.parts.splice(k, 1);
      if (!part) return;
      this.input.value = qaudio.query.writePart(part);
      this.draw();
      this.input.focus();
      this.input.setSelectionRange(this.input.value.length, this.input.value.length);
      this.suggest();
    }

    /** What was written is done: its parts join the others. False when it cannot be read. */
    finish(everywhere) {
      const text = this.input.value;
      try {
        this.parts.push(...qaudio.query.parse(text));
      } catch (error) {
        this.say(error, text);
        return false;
      }
      this.input.value = "";
      this.draw();
      this.tell(everywhere);
      return true;
    }

    /** Hand the query over. `everywhere`: it is for all vaults, not only for the one it was asked in. */
    tell(everywhere) {
      const text = qaudio.query.write(this.parts);
      if (text === this.said && !everywhere) return;
      this.said = text;
      this.search(text, everywhere);
    }

    /** Where it looks is said, where there are several vaults. */
    looks(where) {
      this.where = where ? `Search ${where}` : "Search";
      this.input.setAttribute("aria-label", this.where);
      this.input.placeholder = this.parts.length ? "" : this.where;
    }

    say(error, text) {
      this.wrong.hidden = !error;
      this.input.setAttribute("aria-invalid", error ? "true" : "false");
      if (!error) return;
      const part = text.slice(error.from, error.to).trim();
      this.wrong.replaceChildren(...(part ? [make("strong", {}, part), ": "] : []), error.message);
    }

    // --- suggestions ---

    suggest() {
      this.ends();
      if (root.document.activeElement !== this.input || !this.suggestions) return;
      const { value } = this.input;
      // (an empty box is quiet, until the arrow asks for something)
      this.listed = value.trim() || this.asked ? this.suggestions.for(value, this.input.selectionStart, !this.parts.length) : [];
      let kind;
      this.list.replaceChildren(
        ...this.listed.map((one, k) => {
          const what = one.kind ?? one.field;
          const first = what !== kind; // each kind is named once
          kind = what;
          return make("li", { role: "option", id: `suggestion-${k}`, "aria-selected": "false" },
            make("span.kind", {}, first && what),
            this.picture(one),
            make("span.text", {}, one.text),
            one.about && make("span.more", {}, one.about),
            one.count && make("span.n", {}, qaudio.number(one.count)));
        }),
      );
      this.list.hidden = !this.listed.length;
      this.input.setAttribute("aria-expanded", String(!this.list.hidden));
      this.at = -1;
      const [first] = this.listed;
      this.mark(first && !("insert" in first) ? 0 : -1); // what Enter does is seen before
    }

    mark(at) {
      this.list.children[this.at]?.setAttribute("aria-selected", "false");
      this.at = at;
      const marked = this.list.children[at];
      marked?.setAttribute("aria-selected", "true");
      marked?.scrollIntoView({ block: "nearest" });
      if (marked) this.input.setAttribute("aria-activedescendant", marked.id);
      else this.input.removeAttribute("aria-activedescendant");
    }

    close() {
      this.asked = false;
      this.list.hidden = true;
      this.mark(-1);
      this.input.setAttribute("aria-expanded", "false");
    }

    /** Take a suggestion: it is opened or played; or looked for; or it goes into the box, where a field
     * waits for its value, and a value finishes its part. */
    take(one) {
      const { input } = this;
      if (one.words) return this.done(one.everywhere);
      if (!("insert" in one)) {
        input.value = "";
        this.ends();
        this.close();
        input.blur();
        return this.open(one);
      }
      input.value = input.value.slice(0, one.from) + one.insert + input.value.slice(one.to).trimStart();
      const caret = one.from + one.insert.length;
      input.focus();
      input.setSelectionRange(caret, caret);
      if (one.insert.endsWith(":")) this.suggest();
      else this.done();
    }

    done(everywhere) {
      if (this.finish(everywhere)) this.close();
    }

    key(event) {
      const { listed, input } = this;
      const open = !this.list.hidden;
      if (event.isComposing) return; // an accent or a character is still being put together
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        if (!open) {
          this.asked = true;
          this.suggest();
        } else {
          const step = event.key === "ArrowDown" ? 1 : -1;
          this.mark(((this.at + step + 1 + listed.length + 1) % (listed.length + 1)) - 1);
        }
      } else if (event.key === "Enter") {
        if (open && this.at >= 0) this.take(listed[this.at]);
        else this.done();
      } else if (event.key === "Tab" && open && this.at >= 0 && "insert" in listed[this.at]) this.take(listed[this.at]);
      else if (event.key === "Escape") {
        if (open) this.close();
        else input.blur();
      } else if (event.key === "Backspace" && !input.selectionEnd && this.parts.length) this.edit(this.parts.length - 1);
      else return;
      event.preventDefault();
      event.stopPropagation();
    }
  }

  qaudio.Box = Box;
})(typeof window === "undefined" ? globalThis : window);
