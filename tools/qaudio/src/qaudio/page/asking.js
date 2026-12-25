// A small window that asks for a name, or whether something is really meant.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;

  /** Ask. `fields` are `{ name, label, value, long, needed }`. What comes back is what was written, by the names of
   * the fields, or null. */
  qaudio.ask = ({ title, text, fields = [], button }) =>
    new Promise((resolve) => {
      const form = make("form", { method: "dialog" }, make("h2", {}, title), text && make("p", {}, text),
        fields.map(({ name, label, value = "", long, needed }) =>
          make("label", {}, label, long ? make("textarea", { name, rows: 3 }, value) : make("input", { name, value, required: needed, autocomplete: "off" }))),
        make("div.actions", {}, make("button.button.play", { value: "yes" }, button), make("button.button", { type: "button", onclick: () => dialog.close() }, "Cancel")));
      const dialog = make("dialog.asking", { "aria-label": title }, form);
      dialog.addEventListener("close", () => {
        dialog.remove();
        resolve(dialog.returnValue === "yes" ? Object.fromEntries([...new FormData(form)].map(([name, value]) => [name, value.trim()])) : null);
      });
      document.body.append(dialog);
      dialog.showModal();
      form.querySelector("input")?.select();
    });
})(typeof window === "undefined" ? globalThis : window);
