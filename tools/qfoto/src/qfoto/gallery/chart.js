// The drawing of the map, from qfoto's own files, which `world.py` makes from Natural Earth. The map is
// drawn in tiles that are kept: while it moves they are only put in another place, and a tile not drawn
// yet is shown from a coarser one. The names are written over them.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const TILE = 256;
  const CLOSEST = 12;
  const TIME = 7; // milliseconds of each frame for drawing tiles, and as many for names
  const SOME = 5000; // letters of a layer unpacked at a time
  const [EDGE, HIGH] = [3, 22]; // of a name: the space beside it, and how high it is with its rim
  const COLOURS = ["sea", "land", "urban", "river", "road", "highway", "state", "border", "name", "country"];
  const LAYERS = [
    // name, colour, from which zoom, and for a line how wide at zooms 4 and 10, and its dashes
    ["land", "land", 0],
    ["urban", "urban", 7],
    ["lakes", "sea", 0],
    ["rivers", "river", 3, 0.7, 1.6],
    ["roads", "road", 8, 0.5, 1.2],
    ["highways", "highway", 5, 0.5, 2],
    ["states", "state", 4, 0.7, 1, [3, 2]],
    ["disputed", "border", 0, 0.9, 1.6, [4, 3]],
    ["borders", "border", 0, 0.9, 1.6],
  ];
  const levelOf = (zoom) => (zoom < 4 ? 0 : zoom < 7 ? 1 : 2);

  /** Draws the lines of a layer with a pen that has `moveTo`, `lineTo` and `closePath`, a part at each
   * `more()`, until that says it is done. How they are packed is told in `world.py`. */
  class Lines {
    constructor(text, pen, closed) {
      Object.assign(this, { text, pen, closed, at: 0, x: 0, y: 0, left: 0 });
    }

    more(letters = Infinity) {
      const { text, pen, closed } = this;
      let { at, x, y, left } = this;
      const until = Math.min(text.length, at + letters);
      const next = () => {
        let bits = text.charCodeAt(at++) - 35;
        if (bits < 32) return bits;
        let value = 0;
        for (let shift = 0; ; shift += 5) {
          if (bits === 91) bits = 57;
          value |= (bits & 31) << shift;
          if (bits < 32) return value;
          bits = text.charCodeAt(at++) - 35;
        }
      };
      while (at < until) {
        const begins = left === 0;
        if (begins) left = next();
        let step = next();
        x += step & 1 ? -(step + 1) >> 1 : step >> 1;
        step = next();
        y += step & 1 ? -(step + 1) >> 1 : step >> 1;
        begins ? pen.moveTo(x, y) : pen.lineTo(x, y);
        if (--left === 0 && closed) pen.closePath();
      }
      Object.assign(this, { at, x, y, left });
      return at >= text.length;
    }
  }

  /** The lines of a layer, each as `[x, y, x, y, …]`. */
  function unpack(text) {
    const lines = [];
    new Lines(text, { moveTo: (x, y) => lines.push([x, y]), lineTo: (x, y) => lines.at(-1).push(x, y) }, false).more();
    return lines;
  }

  /** The map's files, each read when it is first needed; one for all the maps of a page. */
  class World {
    constructor(folder) {
      this.folder = folder;
      this.files = new Map(); // the name of a file -> its squares, by their place
      this.waiting = new Set(); // what to call when something has arrived
      this.names = null;
    }

    async open() {
      return (this.opening ??= (async () => {
        const main = await qfoto.load(`${this.folder}/world.js`, "world world");
        this.levels = main.levels;
        this.there = new Set(main.squares);
        this.files.set("0-0-0", { "0-0": { text: main, paths: {} } });
        this.told(true);
        this.names = await qfoto.load(`${this.folder}/names.js`, "world names");
        this.told(true);
      })());
    }

    told(all = false) {
      for (const call of this.waiting) call(all);
    }

    /** A square of a level: null when there is only sea, undefined while its file is read. */
    square(level, x, y) {
      if (!this.there) return undefined;
      const [, together] = this.levels[level];
      const name = `${level}-${Math.floor(x / together)}-${Math.floor(y / together)}`;
      if (level && !this.there.has(name)) return null;
      const file = this.files.get(name);
      if (file) return file[`${x}-${y}`] || null;
      if (file === null) return undefined; // asked for
      this.files.set(name, null);
      qfoto.load(`${this.folder}/${name}.js`, `world ${name}`)
        .catch(() => ({})) // as if there were sea
        .then((squares) => {
          this.files.set(name, Object.fromEntries(Object.entries(squares).map(([place, text]) => [place, { text, paths: {} }])));
          this.told();
        });
      return undefined;
    }

    /** The path of a layer; null while it is not all made, for a coast can have very many points. */
    path(square, layer, closed) {
      const { paths, text } = square;
      if (!paths[layer]) {
        const path = new Path2D();
        paths[layer] = { path, lines: new Lines(text[layer], path, closed) };
      }
      const made = paths[layer];
      if (made.lines && made.lines.more(SOME)) made.lines = null;
      return made.lines ? null : made.path;
    }
  }

  class Chart {
    /** `again()` is called when `more()` has something to do; `again(true)` when all of it is to be
     * drawn anew. */
    constructor(world, again) {
      Object.assign(this, { world, again, todo: [], written: true });
      this.canvas = qfoto.make("canvas");
      this.named = []; // the names on the map: [drawn, x, y], in the canvas's own pixels
      this.element = qfoto.make("div.chart", { "aria-hidden": "true" }, this.canvas);
      this.tiles = new Map(); // "z/x/y" -> its canvas, the last used last
      this.words = new Map(); // names, each drawn once
      this.pen = this.canvas.getContext("2d", { alpha: false });
      this.dark = root.matchMedia("(prefers-color-scheme: dark)");
      this.dark.addEventListener("change", () => {
        this.colours = null;
        this.tiles.clear();
        this.words.clear();
        again(true);
      });
      world.waiting.add((all) => again(all));
      world.open().catch((error) => ((this.failed = error), again(true)));
    }

    /** Draw the map around a place, `{ x, y, zoom }`, so many pixels wide and high: the tiles there are,
     * and in the place of the others coarser ones, until `more()` has drawn them. `named`: the names
     * of this place are written already. */
    draw({ x, y, zoom }, width, height, named = false) {
      const { canvas, pen } = this;
      const dense = root.devicePixelRatio || 1;
      if (dense !== this.dense) this.tiles.clear(), this.words.clear();
      this.dense = dense;
      if (canvas.width !== Math.round(width * dense) || canvas.height !== Math.round(height * dense)) {
        canvas.width = Math.round(width * dense);
        canvas.height = Math.round(height * dense);
      }
      this.colours ??= Object.fromEntries(COLOURS.map((name) => [name, getComputedStyle(canvas).getPropertyValue(`--map-${name}`).trim()]));
      pen.setTransform(1, 0, 0, 1, 0, 0);
      pen.fillStyle = this.colours.sea;
      pen.fillRect(0, 0, canvas.width, canvas.height);
      Object.assign(this, { todo: [], written: true, done: false });
      if (!this.world.levels) return;
      const near = Math.max(0, Math.min(CLOSEST, Math.round(zoom)));
      const size = TILE * 2 ** (zoom - near) * dense; // of a tile, in the canvas's own pixels
      const many = 2 ** near;
      const [left, top] = [canvas.width / 2 - x * many * size, canvas.height / 2 - y * many * size];
      const todo = [];
      for (let row = Math.max(0, Math.floor(-top / size)); row < many && top + row * size < canvas.height; row++) {
        for (let column = Math.floor(-left / size); left + column * size < canvas.width; column++) {
          const place = [near, ((column % many) + many) % many, row];
          // The edges are whole pixels, so that no seam shows between two tiles.
          const [a, b] = [Math.round(left + column * size), Math.round(top + row * size)];
          const box = [a, b, Math.round(left + (column + 1) * size) - a, Math.round(top + (row + 1) * size) - b];
          const tile = this.kept(place);
          if (tile) pen.drawImage(tile, ...box);
          else {
            this.coarser(place, box);
            todo.push([place, box, Math.hypot(a + size / 2 - canvas.width / 2, b + size / 2 - canvas.height / 2)]);
          }
        }
      }
      this.keep = Math.max(48, 3 * (Math.ceil(canvas.width / size) + 1) * (Math.ceil(canvas.height / size) + 1));
      this.writes = [{ x, y, zoom }, width, height];
      this.written = named || this.write(...this.writes);
      for (const name of this.named) pen.drawImage(...name);
      this.todo = todo.sort((a, b) => a[2] - b[2]); // those in the middle first
      this.done = this.written && !todo.length;
      if (!this.done) this.again();
    }

    /** Draw some of the names and tiles that were not there yet, for as long as there is time. */
    more() {
      if (!this.written) {
        this.written = this.write(...this.writes);
        return this.written ? this.draw(...this.writes, true) : this.again();
      }
      const from = performance.now();
      let some = false;
      this.todo = this.todo.filter(([place, box]) => {
        if (some && performance.now() - from > TIME) return true;
        const how = this.tile(place);
        if (how !== "waits") some = true;
        if (how === "drawn") {
          this.show(this.kept(place), box);
        }
        return how !== "drawn";
      });
      this.done = !this.todo.length;
      if (some && !this.done) this.again(); // (a square that arrives calls it too)
    }

    /** Put a tile in its place, and the names there over it. */
    show(tile, box) {
      const { pen } = this;
      const [left, top, wide, high] = box;
      pen.save();
      pen.beginPath();
      pen.rect(...box);
      pen.clip();
      pen.drawImage(tile, ...box);
      for (const [drawn, x, y] of this.named) if (x < left + wide && x + drawn.width > left && y < top + high && y + drawn.height > top) pen.drawImage(drawn, x, y);
      pen.restore();
    }

    kept(place) {
      const key = place.join("/");
      const tile = this.tiles.get(key);
      if (tile) this.tiles.delete(key), this.tiles.set(key, tile);
      return tile;
    }

    /** Show a place from a tile of a lower zoom, until its own is drawn. */
    coarser([zoom, x, y], box) {
      for (let up = 1; up <= Math.min(zoom, 5); up++) {
        const tile = this.kept([zoom - up, x >> up, y >> up]);
        if (!tile) continue;
        const part = tile.width / 2 ** up;
        this.pen.drawImage(tile, (x % 2 ** up) * part, (y % 2 ** up) * part, part, part, ...box);
        return;
      }
    }

    /** Draw a tile and keep it: "drawn", or "waits" while its square is read, or "begun". */
    tile(place) {
      const [zoom, x, y] = place;
      const level = levelOf(zoom);
      const [across, , units] = this.world.levels[level];
      const inSquare = 2 ** zoom / across; // tiles
      const square = this.world.square(level, Math.floor(x / inSquare), Math.floor(y / inSquare));
      if (square === undefined) return "waits";
      const layers = square ? LAYERS.filter(([name, , from]) => zoom >= from && square.text[name]) : [];
      for (const [name, , , line] of layers) if (!this.world.path(square, name, line === undefined)) return "begun";
      const tile = root.document.createElement("canvas");
      tile.width = tile.height = Math.round(TILE * this.dense);
      const pen = tile.getContext("2d", { alpha: false }); // (nothing to see through: quicker to copy)
      pen.fillStyle = this.colours.sea;
      pen.fillRect(0, 0, tile.width, tile.height);
      if (square) {
        const scale = (tile.width * inSquare) / units;
        pen.setTransform(scale, 0, 0, scale, -(x % inSquare) * tile.width, -(y % inSquare) * tile.width);
        pen.lineJoin = "round";
        for (const [name, colour, , thin, wide, dashes] of layers) {
          const path = this.world.path(square, name);
          if (thin === undefined) {
            pen.fillStyle = this.colours[colour];
            pen.fill(path, "evenodd");
            continue;
          }
          const pixel = this.dense / scale;
          pen.strokeStyle = this.colours[colour];
          pen.lineWidth = (thin + (wide - thin) * Math.max(0, Math.min(1, (zoom - 4) / 6))) * pixel;
          pen.setLineDash((dashes || []).map((dash) => dash * pixel));
          pen.stroke(path);
        }
      }
      this.tiles.set(place.join("/"), tile);
      while (this.tiles.size > this.keep) this.tiles.delete(this.tiles.keys().next().value);
      return "drawn";
    }

    // --- names ---

    /** Which names are on the map, and where: countries from afar, towns from nearer by, the more
     * important first; none over another. A name is slow the first time: when they took their time, the
     * others have their place kept, and it answers false. */
    write({ x, y, zoom }, width, height) {
      const { names } = this.world;
      const { dense } = this;
      this.named = [];
      if (!names) return true;
      const until = performance.now() + TIME;
      let all = true;
      const scale = TILE * 2 ** zoom;
      const taken = [];
      const free = (box) => {
        for (const other of taken) if (box[0] < other[2] && box[2] > other[0] && box[1] < other[3] && box[3] > other[1]) return false;
        return taken.push(box);
      };
      const place = (across, down) => {
        const by = across / 1e6 - x;
        return [(by - Math.round(by)) * scale + width / 2, (down / 1e6 - y) * scale + height / 2];
      };
      const put = (drawn, left, middle) => this.named.push([drawn, Math.round((left - EDGE) * dense), Math.round(middle * dense - drawn.height / 2)]);
      if (zoom >= 1.7 && zoom < 7) {
        for (const [across, down, from, name] of names.countries) {
          if (from > zoom + 0.3) continue;
          const [left, middle] = place(across, down);
          if (left < -60 || left > width + 60 || middle < 0 || middle > height) continue;
          const word = this.word(name, "country", zoom < 4 ? 11 : 13, 600, until);
          const half = word.wide / 2;
          if (!free([left - half - 4, middle - 9, left + half + 4, middle + 9])) continue;
          if (word.drawn) put(word.drawn, left - half, middle);
          else all = false;
        }
      }
      if (zoom >= 3.5) {
        for (const [across, down, from, name, capital] of names.towns) {
          if (from > zoom || taken.length > 90) break;
          const [left, middle] = place(across, down);
          if (left < -80 || left > width + 10 || middle < -10 || middle > height + 10) continue;
          const word = this.word(name, "name", zoom < 6 ? 11 : 12, 400, until);
          if (!free([left - 5, middle - 8, left + word.wide + 9, middle + 8])) continue;
          if (!word.drawn) {
            all = false;
            continue;
          }
          put(word.drawn, left + 6, middle);
          put(this.dot(capital ? 3 : 2), left, middle);
        }
      }
      return all;
    }

    /** The dot of a town, drawn once: its middle is where its name's left edge would be. */
    dot(wide) {
      const kept = this.words.get(wide);
      if (kept) return kept;
      const drawn = root.document.createElement("canvas");
      const pen = drawn.getContext("2d");
      drawn.width = drawn.height = 2 * EDGE * this.dense;
      pen.fillStyle = this.colours.name;
      pen.arc(drawn.width / 2, drawn.width / 2, wide * this.dense, 0, 7);
      pen.fill();
      this.words.set(wide, drawn);
      return drawn;
    }

    /** A name, drawn once with a rim in the colour of the land, and how wide it is; about how wide it
     * is going to be when it is new and it is too late to draw it. */
    word(name, colour, size, weight, until) {
      const key = `${weight} ${size} ${name}`;
      const kept = this.words.get(key);
      if (kept) return kept;
      if (performance.now() > until) return { wide: name.length * size * 0.58 };
      const drawn = root.document.createElement("canvas");
      const pen = drawn.getContext("2d");
      const font = `${weight} ${size}px ${(this.font ??= getComputedStyle(this.canvas).fontFamily)}`;
      pen.font = font;
      const wide = pen.measureText(name).width;
      drawn.width = Math.ceil((wide + 2 * EDGE) * this.dense);
      drawn.height = HIGH * this.dense;
      pen.setTransform(this.dense, 0, 0, this.dense, 0, 0);
      Object.assign(pen, { font, textBaseline: "middle", lineJoin: "round", lineWidth: 3, strokeStyle: this.colours.land, fillStyle: this.colours[colour] });
      pen.strokeText(name, EDGE, HIGH / 2);
      pen.fillText(name, EDGE, HIGH / 2);
      const word = { drawn, wide };
      this.words.set(key, word);
      if (this.words.size > 600) this.words.delete(this.words.keys().next().value);
      return word;
    }
  }

  Object.assign(qfoto, { World, Chart });
  Object.assign(Chart, { unpack, CLOSEST });
})(typeof window === "undefined" ? globalThis : window);
