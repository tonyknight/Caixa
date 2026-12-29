// Pictures side by side: artists, people, years. As many in a line as the page is wide.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;
  const GAP = 20;
  const WORDS = 58; // pixels beneath a picture
  const WIDE = 9 / 16; // how high a still is, of its width
  const TONES = 8;

  class Tiles {
    /** `draw(k)` makes the k-th tile. `wide`: its picture is a still, not a square. `lines`: how many lines there may be; `all`: a link to all of them,
     * hidden when all are here. `beneath`: how many pixels each has beneath its words, for something more. */
    constructor(scroller, { count, draw, least = 150, lines = Infinity, all, about, wide = false, beneath = 0 }) {
      Object.assign(this, { scroller, every: count, tile: draw, least, lines, all, beneath, high: wide ? WIDE : 1 });
      this.element = make("div.tiles", { role: "list", ...about });
      // (what has buttons beneath it is gone through with Tab, one by one)
      if (!beneath) this.steps = new qvideo.Steps(this, "a.tile");
    }

    get many() {
      return this.count;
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
        this.rows = new qvideo.Rows(this.scroller, { count: Math.ceil(this.count / this.across), height: Math.round(size * this.high + WORDS + this.beneath + GAP), draw: (line) => this.line(line), about: { role: "presentation" } });
        if (this.count) this.rows.element.style.height = `${this.rows.count * this.rows.height - GAP}px`; // nothing beneath the last
        this.element.replaceChildren(this.rows.element);
      }
      this.rows.measure();
    }

    place() {
      if (this.rows.place()) this.steps?.settle(!this.rows.range[0]);
    }

    /** Scroll to a tile. */
    jump(k) {
      this.rows.jump(Math.floor(k / this.across), GAP);
    }

    line(line) {
      const from = line * this.across;
      const tiles = Array.from({ length: Math.min(this.across, this.count - from) }, (_, k) => make("div", { role: "listitem" }, this.tile(from + k)));
      return make("div.line", { role: "presentation" }, tiles);
    }
  }

  /** A picture, or the first letters of a name on a colour that is always the same for it. */
  qvideo.picture = (address, name, more = "") => {
    if (address) return make(`img.picture${more}`, { src: address, alt: "", loading: "lazy", decoding: "async" });
    const words = qvideo.words(name.replace(/^(the|a) /i, "")).split(" ").filter(Boolean);
    const letters = words.length > 1 ? words[0][0] + words[1][0] : (words[0] ?? name).slice(0, 2);
    let tone = 0;
    for (const letter of name) tone = (tone * 31 + letter.codePointAt(0)) % 9973;
    return make(`span.picture.letters.tone${tone % TONES}${more}`, { "aria-hidden": "true" }, make("span", {}, letters.toUpperCase()));
  };

  Object.assign(qvideo, { Tiles });
  Object.assign(Tiles, { GAP, WORDS, WIDE });
})(typeof window === "undefined" ? globalThis : window);
