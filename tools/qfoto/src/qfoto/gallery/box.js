// The search box: the query, each part of it a tag that can be taken away or changed, and room to
// write more. The photos follow while it is typed. What cannot be read is said, and changes nothing.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const { make } = qfoto;
  const PAUSE = 80; // milliseconds after a key before the photos follow

  class Box {
    /** `changed(text, typing)` is called with the new query; `save()`, where there is one, to keep it. */
    constructor(suggestions, changed, save = null) {
      Object.assign(this, { suggestions, changed });
      this.parts = [];
      this.listed = [];
      this.at = -1; // the suggestion that is marked
      this.tags = make("span.tags");
      this.input = make("input", {
        type: "text", role: "combobox", placeholder: "Search", "aria-label": "Search the photos", "aria-expanded": "false",
        "aria-controls": "suggestions", "aria-autocomplete": "list", autocomplete: "off", autocapitalize: "off", spellcheck: "false",
      });
      this.clear = make("button.clear", { type: "button", "aria-label": "Show all photos", title: "Show all photos", hidden: true, onclick: () => this.remove() }, "×");
      this.save = save && make("button.save", { type: "button", title: "Save as a smart album", hidden: true, onclick: () => (this.finish() ? save() : null) }, "Save");
      this.field = make("div.field", {}, this.tags, this.input, make("span.ends", {}, this.save, this.clear));
      this.list = make("ul.suggestions", { id: "suggestions", role: "listbox", "aria-label": "Suggestions", hidden: true });
      this.wrong = make("p.wrong", { role: "status", hidden: true });
      this.element = make("div.search", { role: "search" }, this.field, this.list, this.wrong);
      this.input.addEventListener("input", () => this.typed());
      this.input.addEventListener("keydown", (event) => this.key(event));
      this.input.addEventListener("focus", () => this.suggest());
      this.input.addEventListener("click", () => this.suggest());
      this.input.addEventListener("blur", () => this.left());
      this.field.addEventListener("mousedown", (event) => {
        if (event.target.closest("button, input")) return;
        event.preventDefault();
        this.input.focus();
      });
      // (`mousedown` would take the place of writing away from the box)
      this.list.addEventListener("mousedown", (event) => event.preventDefault());
      this.list.addEventListener("click", (event) => {
        const chosen = event.target.closest("[role=option]");
        if (chosen) this.take(this.listed[[...this.list.children].indexOf(chosen)]);
      });
    }

    /** Show a query that came from elsewhere: a panel, the address, going back. */
    show(text) {
      if (text === this.said) return;
      this.said = text;
      this.typing = false;
      clearTimeout(this.waiting);
      try {
        this.parts = qfoto.query.parse(text);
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
          const text = qfoto.query.writePart(part);
          const [field, value] = part.field ? [`${part.field}: `, part.values.join(" or ")] : ["", text.replace(/^-/, "")];
          return make("span.tag", { class: part.not ? "tag not" : "tag" },
            make("button.change", { type: "button", title: `Change ${text}`, onclick: () => this.edit(k) },
              part.not ? make("i", {}, "not ") : null, field ? make("span.name", {}, field) : null, value),
            make("button.gone", { type: "button", "aria-label": `Remove ${text}`, title: "Remove", onclick: () => this.remove(k) }, "×"));
        }),
      );
      this.ends();
      this.input.placeholder = this.parts.length ? "" : "Search";
      // (once, with the page's own layout: asking for the width now would need one more)
      requestAnimationFrame(() => (this.field.scrollLeft = 1e6));
    }

    /** The buttons at the end of the box are there when there is something for them to do. */
    ends() {
      this.clear.hidden = !this.parts.length && !this.input.value;
      if (this.save) this.save.hidden = this.clear.hidden;
    }

    // --- changing it ---

    /** Take away one part, or all of them. */
    remove(k) {
      if (k === undefined) this.parts = [];
      else this.parts.splice(k, 1);
      if (k === undefined) this.input.value = "";
      this.say(null);
      this.draw();
      this.tell(this.parts);
      this.input.focus();
      this.close();
    }

    /** Put a part back where it can be written. */
    edit(k) {
      this.finish();
      const [part] = this.parts.splice(k, 1);
      if (!part) return;
      this.input.value = qfoto.query.writePart(part);
      this.draw();
      this.input.focus();
      this.input.setSelectionRange(this.input.value.length, this.input.value.length);
      this.suggest();
    }

    /** A key was typed: the photos follow after a moment. */
    typed() {
      this.suggest();
      this.ends();
      clearTimeout(this.waiting);
      this.waiting = setTimeout(() => {
        const parts = this.read();
        if (parts) this.tell([...this.parts, ...parts], true);
        // While something can still be suggested the query is only unfinished, not wrong.
        else if (!this.listed.length) this.say(this.error, this.input.value);
      }, PAUSE);
    }

    /** What is written so far as parts; null when it cannot be read. */
    read() {
      try {
        const parts = qfoto.query.parse(this.input.value);
        this.say(null);
        return parts;
      } catch (error) {
        this.error = error;
        return null;
      }
    }

    /** What was written is done: its parts join the others. */
    finish() {
      clearTimeout(this.waiting);
      if (!this.input.value.trim()) return (this.input.value = ""), true;
      const parts = this.read();
      if (!parts) return this.say(this.error, this.input.value), false;
      this.parts.push(...parts);
      this.input.value = "";
      this.draw();
      this.tell(this.parts, this.typing);
      this.typing = false;
      return true;
    }

    left() {
      this.close();
      if (this.input.value.trim()) this.finish();
    }

    /** Hand the query over. While it is typed each new one takes the last one's place in the history. */
    tell(parts, typing = false) {
      const text = qfoto.query.write(parts);
      if (text === this.said) return;
      this.said = text;
      this.changed(text, typing && this.typing);
      this.typing = typing;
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
      if (root.document.activeElement !== this.input) return;
      this.listed = this.suggestions.for(this.input.value, this.input.selectionStart);
      this.mark(-1);
      this.list.replaceChildren(
        ...this.listed.map((one, k) =>
          make("li", { role: "option", id: `suggestion-${k}`, "aria-selected": "false" },
            one.field ? make("span.kind", {}, one.field) : null,
            make("span.text", {}, one.text),
            one.about ? make("span.about", {}, one.about) : null,
            one.count ? make("span.n", {}, qfoto.number(one.count)) : null)),
      );
      this.list.hidden = !this.listed.length;
      this.input.setAttribute("aria-expanded", String(!this.list.hidden));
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
      this.list.hidden = true;
      this.mark(-1);
      this.input.setAttribute("aria-expanded", "false");
    }

    /** Take a suggestion: a field waits for its value; a value finishes its part. */
    take(one) {
      const { input } = this;
      input.value = input.value.slice(0, one.from) + one.insert + input.value.slice(one.to).trimStart();
      const caret = one.from + one.insert.length;
      input.focus();
      input.setSelectionRange(caret, caret);
      if (one.insert.endsWith(":") || !this.finish()) this.typed();
      else this.close();
    }

    key(event) {
      const { listed, input } = this;
      const open = !this.list.hidden;
      if (event.isComposing) return; // an accent or a character is still being put together
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        if (!open) this.suggest();
        else {
          const step = event.key === "ArrowDown" ? 1 : -1;
          this.mark(((this.at + step + 1 + listed.length + 1) % (listed.length + 1)) - 1);
        }
      } else if (event.key === "Enter") {
        if (open && this.at >= 0) this.take(listed[this.at]);
        else if (this.finish()) this.close();
      } else if (event.key === "Tab" && open && this.at >= 0) this.take(listed[this.at]);
      else if (event.key === "Escape") {
        if (open) this.close();
        else input.blur();
      } else if (event.key === "Backspace" && !input.selectionEnd && this.parts.length) this.edit(this.parts.length - 1);
      else return;
      event.preventDefault();
      event.stopPropagation();
    }
  }

  qfoto.Box = Box;
})(window);
