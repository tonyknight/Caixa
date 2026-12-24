// Where photos are on the map, and which of them are one mark: those in the same cell of a grid laid
// over the world, whose cells are as large on the screen at every zoom. The map is a square, 0 to 1
// from the west and from the north; at zoom 0 it is 256 pixels wide, and twice as wide at each next.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const CELL = 72; // pixels
  const HALF = 25; // half of a mark, and a little space

  const across = (longitude) => (longitude + 180) / 360;
  const down = (latitude) => {
    const y = (Math.max(-85.0511, Math.min(85.0511, latitude)) * Math.PI) / 180;
    return (1 - Math.asinh(Math.tan(y)) / Math.PI) / 2;
  };
  const longitude = (x) => x * 360 - 180;
  const latitude = (y) => (Math.atan(Math.sinh(Math.PI * (1 - 2 * y))) * 180) / Math.PI;

  class Marks {
    /** Of these rows, those with a position, in the same order. */
    constructor(store, rows) {
      this.store = store;
      this.rows = rows.filter((row) => store.latitude[row] === store.latitude[row]);
      this.x = Float64Array.from(this.rows, (row) => across(store.longitude[row]));
      this.y = Float64Array.from(this.rows, (row) => down(store.latitude[row]));
    }

    /** The part of the map that holds them all: `{ left, top, right, bottom }`; null for none. It goes
     * over the edge of the map, past 1, where that is the shorter way. */
    bounds() {
      if (!this.rows.length) return null;
      let [left, right, top, bottom, here, there] = [1, 0, 1, 0, 2, 0];
      for (let k = 0; k < this.x.length; k++) {
        const [x, y] = [this.x[k], this.y[k]];
        const beyond = x < 0.5 ? x + 1 : x;
        if (x < left) left = x;
        if (x > right) right = x;
        if (beyond < here) here = beyond;
        if (beyond > there) there = beyond;
        if (y < top) top = y;
        if (y > bottom) bottom = y;
      }
      return there - here < right - left ? { left: here, right: there, top, bottom } : { left, right, top, bottom };
    }

    /** How many are in a part of the map. */
    within({ left, top, right, bottom }) {
      if (right - left >= 1) [left, right] = [0, 1];
      const from = left - Math.floor(left);
      const to = from + right - left;
      let many = 0;
      for (let k = 0; k < this.x.length; k++) {
        const x = this.x[k] < from ? this.x[k] + 1 : this.x[k];
        if (x <= to && this.y[k] >= top && this.y[k] <= bottom) many++;
      }
      return many;
    }

    /** The marks at a whole zoom, in a part of the map: `{ key, x, y, n, row, area }`. `row` is the
     * first of its photos; `area` is south, west, north and east, just large enough for them. */
    at(zoom, { left, top, right, bottom }) {
      const cells = (256 * 2 ** zoom) / CELL;
      const [first, last] = [Math.max(0, Math.floor(top * cells)), Math.floor(bottom * cells)];
      const every = Math.ceil(cells);
      const from = right - left >= 1 ? 0 : Math.floor((left - Math.floor(left)) * cells);
      const width = right - left >= 1 ? every : Math.min(every, Math.floor((right - left) * cells) + 2);
      const { x, y } = this;
      const place = new Int32Array(Math.max(0, last - first + 1) * width).fill(-1); // of each cell, its mark
      const marks = [];
      for (let k = 0; k < x.length; k++) {
        const down = Math.floor(y[k] * cells);
        if (down < first || down > last) continue;
        const column = Math.floor(x[k] * cells);
        const across = column < from ? column + every - from : column - from;
        if (across >= width) continue;
        const at = (down - first) * width + across;
        if (place[at] < 0) {
          place[at] = marks.length;
          marks.push({ key: down * every + column, column, line: down, n: 0, row: this.rows[k], x: 0, y: 0, west: 1, east: 0, north: 1, south: 0 });
        }
        const mark = marks[place[at]];
        mark.n++;
        mark.x += x[k];
        mark.y += y[k];
        if (x[k] < mark.west) mark.west = x[k];
        if (x[k] > mark.east) mark.east = x[k];
        if (y[k] < mark.north) mark.north = y[k];
        if (y[k] > mark.south) mark.south = y[k];
      }
      const found = new Map(marks.map((mark) => [mark.key, mark]));
      // A mark is where its photos are, on average; with another beside it, inside its own cell.
      for (const mark of found.values()) {
        const beside = (across, down) => found.has((mark.line + down) * every + mark.column + across);
        const inside = (value, cell) => Math.max(cell * CELL + HALF, Math.min((cell + 1) * CELL - HALF, value * cells * CELL)) / (cells * CELL);
        mark.x /= mark.n;
        mark.y /= mark.n;
        if ([-1, 0, 1].some((n) => beside(-1, n) || beside(1, n))) mark.x = inside(mark.x, mark.column);
        if ([-1, 0, 1].some((n) => beside(n, -1) || beside(n, 1))) mark.y = inside(mark.y, mark.line);
        mark.area = this.area(mark);
      }
      return marks;
    }

    /** South, west, north and east in degrees, a hair larger, for a photo's position has five places. */
    area({ west, east, north, south }) {
      const round = (value, way) => Math[way](value * 1e5 + (way === "floor" ? 1e-4 : -1e-4)) / 1e5;
      return [round(latitude(south), "floor"), round(longitude(west), "floor"), round(latitude(north), "ceil"), round(longitude(east), "ceil")];
    }
  }

  Object.assign(qfoto, { Marks });
  Object.assign(Marks, { across, down, longitude, latitude, CELL });
})(typeof window === "undefined" ? globalThis : window);
