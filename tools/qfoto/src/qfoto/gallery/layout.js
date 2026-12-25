// Rows of photos at their own proportions, each row as wide as the page.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const NARROW = 0.4; // no photo is drawn narrower or wider than this, for its height
  const WIDE = 3.2;

  /**
   * Lay out the photos `rows` (of a store) in a page `width` wide, about `height` high each.
   * `first[r]` is the place in `rows` where line r begins; `top[r]` is how far down it is.
   */
  qfoto.layout = (rows, shape, width, height, gap) => {
    // (as long as they could ever be, and cut at the end: growing them line by line takes longer)
    const first = new Uint32Array(rows.length + 2);
    const top = new Float64Array(rows.length + 2);
    const high = new Float32Array(rows.length + 1);
    let lines = 0;
    let y = 0;
    let begin = 0;
    let sum = 0;
    const close = (end, fits) => {
      first[lines] = begin;
      top[lines] = y;
      high[lines++] = fits;
      y += fits + gap;
      begin = end;
    };
    for (let k = 0; k < rows.length; k++) {
      const wide = qfoto.proportion(shape[rows[k]]);
      const gaps = (k - begin) * gap;
      if ((sum + wide) * height + gaps >= width) {
        // Is the line closer to the height asked for with this photo, or without it?
        const lower = (width - gaps) / (sum + wide);
        const higher = k > begin ? (width - gaps + gap) / sum : Infinity;
        if (higher / height < height / lower) {
          close(k, higher);
          sum = wide;
        } else {
          close(k + 1, lower);
          sum = 0;
        }
      } else sum += wide;
    }
    if (begin < rows.length) close(rows.length, height); // the last line is as high as was asked, and may be short
    first[lines] = rows.length;
    top[lines] = y;
    return {
      lines,
      first: first.slice(0, lines + 1),
      top: top.slice(0, lines + 1),
      high: high.slice(0, lines),
      total: Math.max(0, y - gap),
      gap,
    };
  };

  /** How wide a photo is drawn for its height. */
  qfoto.proportion = (shape) => (shape < NARROW ? NARROW : shape > WIDE ? WIDE : shape);

  /** The line at a distance from the top. */
  qfoto.lineAt = (layout, y) => {
    let low = 0;
    let high = layout.lines - 1;
    while (low < high) {
      const middle = (low + high + 1) >> 1;
      if (layout.top[middle] <= y) low = middle;
      else high = middle - 1;
    }
    return low;
  };

  /** The line a photo is in, by its place in the list. */
  qfoto.lineOf = (layout, place) => {
    let low = 0;
    let high = layout.lines - 1;
    while (low < high) {
      const middle = (low + high + 1) >> 1;
      if (layout.first[middle] <= place) low = middle;
      else high = middle - 1;
    }
    return low;
  };
})(typeof window === "undefined" ? globalThis : window);
