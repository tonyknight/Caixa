// A small window that asks for a name, or whether something is really meant.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;

  /** Ask. `fields` are `{ name, label, value, long, needed, choices }`, `long`: how many lines. What comes back is what was written, by the names of
   * the fields, or null. `save`: does something with it first; when it fails, the window stays, with what was written in it. */
  qvideo.ask = ({ title, text, fields = [], button, save }) =>
    new Promise((resolve) => {
      const form = make("form", { method: "dialog" }, make("h2", {}, title), text && make("p", {}, text),
        fields.map(({ name, label, value = "", long, needed, choices }) =>
          make("label", {}, label, long ? make("textarea", { name, rows: long }, value) : make("input", { name, value, required: needed, autocomplete: "off", list: choices && `${name}-choices` }), choices && make("datalist", { id: `${name}-choices` }, choices.map((one) => make("option", { value: one }))))),
        make("p.wrong", { role: "alert" }), make("div.actions", {}, make("button.button.play", { value: "yes" }, button), make("button.button", { type: "button", onclick: () => dialog.close() }, "Cancel")));
      const dialog = make("dialog.asking", { "aria-label": title }, form);
      const written = () => Object.fromEntries([...new FormData(form)].map(([name, value]) => [name, value.trim()]));
      if (save) form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const [press, wrong] = [".actions .play", ".wrong"].map((what) => form.querySelector(what));
        press.disabled = true;
        wrong.textContent = "";
        try {
          await save(written());
          dialog.close("yes");
        } catch (error) {
          wrong.textContent = error.message;
          press.disabled = false;
        }
      });
      dialog.addEventListener("close", () => {
        dialog.remove();
        resolve(dialog.returnValue === "yes" ? written() : null);
      });
      document.body.append(dialog);
      dialog.showModal();
      form.querySelector("input")?.select();
    });
})(typeof window === "undefined" ? globalThis : window);
