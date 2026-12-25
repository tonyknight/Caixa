// Pictures side by side: artists and albums. As many in a line as the page is wide.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;
  const GAP = 20;
  const WORDS = 58; // pixels beneath a picture
  const TONES = 8;

  class Tiles {
    /** `draw(k)` makes the k-th tile. `lines`: how many lines there may be; `all`: a link to all of them,
     * hidden when all are here. */
    constructor(scroller, { count, draw, least = 150, lines = Infinity, all, about }) {
      Object.assign(this, { scroller, every: count, tile: draw, least, lines, all });
      this.element = make("div.tiles", { role: "list", ...about });
    }

    measure() {
      const wide = this.element.clientWidth;
      if (wide !== this.wide) {
        this.wide = wide;
        this.across = Math.max(2, Math.floor((wide + GAP) / (this.least + GAP)));
        this.count = Math.min(this.every, this.lines * this.across);
        if (this.all) this.all.hidden = this.count === this.every;
        const size = (wide - GAP * (this.across - 1)) / this.across;
        this.element.style.setProperty("--across", this.across);
        this.rows = new qaudio.Rows(this.scroller, { count: Math.ceil(this.count / this.across), height: Math.round(size + WORDS + GAP), draw: (line) => this.line(line), about: { role: "presentation" } });
        if (this.count) this.rows.element.style.height = `${this.rows.count * this.rows.height - GAP}px`; // nothing beneath the last
        this.element.replaceChildren(this.rows.element);
      }
      this.rows.measure();
    }

    place() {
      this.rows.place();
    }

    /** Scroll to a tile. */
    jump(k) {
      this.rows.jump(Math.floor(k / this.across), GAP);
    }

    line(line) {
      const from = line * this.across;
      const tiles = Array.from({ length: Math.min(this.across, this.count - from) }, (_, k) => this.tile(from + k));
      for (const tile of tiles) tile.setAttribute("role", "listitem");
      return make("div.line", { role: "presentation" }, tiles);
    }
  }

  /** A picture, or the first letters of a name on a colour that is always the same for it. */
  qaudio.picture = (address, name, more = "") => {
    if (address) return make(`img.picture${more}`, { src: address, alt: "", loading: "lazy", decoding: "async" });
    const words = qaudio.words(name.replace(/^(the|a) /i, "")).split(" ").filter(Boolean);
    const letters = words.length > 1 ? words[0][0] + words[1][0] : (words[0] ?? name).slice(0, 2);
    let tone = 0;
    for (const letter of name) tone = (tone * 31 + letter.codePointAt(0)) % 9973;
    return make(`span.picture.letters.tone${tone % TONES}${more}`, { "aria-hidden": "true" }, letters.toUpperCase());
  };

  qaudio.Tiles = Tiles;
})(typeof window === "undefined" ? globalThis : window);
