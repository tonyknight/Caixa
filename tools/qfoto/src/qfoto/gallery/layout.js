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
    const first = [];
    const top = [];
    const high = [];
    let y = 0;
    let begin = 0;
    let sum = 0;
    const close = (end, fits) => {
      first.push(begin);
      top.push(y);
      high.push(fits);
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
    if (begin < rows.length) {
      first.push(begin);
      top.push(y);
      high.push(height); // the last line is as high as was asked, and may be short
      y += height + gap;
    }
    first.push(rows.length);
    top.push(y);
    return {
      lines: high.length,
      first: Uint32Array.from(first),
      top: Float64Array.from(top),
      high: Float32Array.from(high),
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
