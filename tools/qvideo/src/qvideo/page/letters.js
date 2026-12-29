// The letters along a long list, or the months along a year, at the right edge: a click, or the arrows and Enter, jumps to
// where one begins.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;
  const LONG = 40; // a list shorter than this needs none

  class Letters {
    constructor() {
      this.element = make("nav.jumps", { hidden: true, onkeydown: (event) => this.key(event) });
    }

    /** The letters of a block: how many places it has, the letter `of` each, and what jumps to one. Or `all` of them, each with
     * its place and its whole name; `kind` says what they are. Or none. */
    show(said) {
      const found = said?.all ?? (said && said.count >= LONG ? qvideo.sort.letters(said.count, said.of) : []);
      this.element.hidden = found.length < 3;
      this.element.setAttribute("aria-label", `Jump to a ${said?.kind ?? "letter"}`);
      this.element.replaceChildren(...found.map(([letter, at, name], k) => make("button", { type: "button", tabindex: k ? "-1" : "0", "aria-label": name ?? (letter === "#" ? "Numbers" : letter === "…" ? "Others" : letter), onclick: () => said.go(at) }, letter)));
    }

    key(event) {
      const steps = { ArrowDown: "nextElementSibling", ArrowUp: "previousElementSibling" };
      const to = event.key in steps && document.activeElement[steps[event.key]];
      if (!to) return;
      to.focus();
      event.preventDefault();
    }
  }

  qvideo.Letters = Letters;
})(typeof window === "undefined" ? globalThis : window);
