// The drawing of the map, from qfoto's own files, which `world.py` makes from Natural Earth. The map is
// drawn in tiles that are kept: while it moves they are only put in another place, and a tile not drawn
// yet is shown from a coarser one. The names are written over them.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const TILE = 256;
  const [CLOSEST, STREET] = [12, 17]; // zooms: with qfoto's own map alone, and with street maps
  const TIME = 7; // milliseconds of each frame for drawing tiles, and as many for names
  const SOME = 5000; // letters of a layer unpacked at a time
  const [EDGE, HIGH] = [3, 22]; // of a name: the space beside it, and how high it is with its rim
  const COLOURS = ["sea", "land", "urban", "river", "road", "highway", "state", "border", "name", "country", "green", "sand", "building", "edge", "street", "avenue", "motorway", "path", "rail", "lane", "way"];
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
  // Of the street maps (`streets.py`), whose squares are 4096 units across: name, colour, from which
  // zoom, and for a line how wide at zooms 12 and 17, its dashes, the colour of its edges, and its own
  // colour from further away, where there is no room for edges.
  const UNITS = 4096;
  const STREETS = [
    ["earth", "land", 0],
    ["green", "green", 0],
    ["sand", "sand", 0],
    ["stream", "sea", 0, 0.8, 5],
    ["water", "sea", 0],
    ["building", "building", 13],
    ["path", "path", 14, 0.5, 2.2, [4, 3]],
    ["rail", "rail", 0, 0.7, 2],
    ["minor", "street", 0, 0.7, 11, null, "edge", "lane"],
    ["major", "avenue", 0, 1.8, 16, null, "edge", "way"],
    ["highway", "motorway", 0, 2.4, 18, null, "edge"],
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
    /** `streets`: the folder of the street maps, if this library has any. */
    constructor(folder, streets) {
      Object.assign(this, { folder, streets, squares: {} }); // zoom -> the street squares there are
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
        if (this.streets) {
          const { squares } = await qfoto.load(`${this.streets}/streets.js`, "world streets").catch(() => ({ squares: {} }));
          this.squares = Object.fromEntries(Object.entries(squares).map(([zoom, places]) => [zoom, new Set(places)]));
          this.told(true);
        }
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

    /** The street squares under a part of the map at a zoom: `[left, top, right, bottom]` in squares of
     * that zoom, and of what zoom they are. */
    streetsIn(zoom, left, top, right, bottom) {
      const from = zoom >= 13 ? 14 : zoom >= 11 ? 12 : 0;
      const there = this.squares[from];
      if (!there) return [];
      const [by, many, found] = [2 ** (from - zoom), 2 ** from, []];
      for (let y = Math.floor(top * by); y < bottom * by; y++) {
        for (let x = Math.floor(left * by); x < right * by; x++) {
          const place = ((x % many) + many) % many;
          if (there.has(`${place}-${y}`)) found.push([from, place, y]);
        }
      }
      return found;
    }

    /** Whether there is a street map of this place, 0 to 1 across and down. */
    hasStreets(x, y) {
      const many = 2 ** 14;
      return Boolean(this.squares[14]?.has(`${Math.floor(x * many)}-${Math.floor(y * many)}`));
    }

    /** A street square: undefined while its file is read. */
    street(place) {
      const name = place.join("-");
      if (this.files.has(name)) return this.files.get(name) || undefined;
      this.files.set(name, null);
      qfoto.load(`${this.streets}/${name}.js`, `world ${name}`)
        .catch(() => ({})) // as if there were nothing
        .then((text) => {
          this.files.set(name, { text, paths: {} });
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
      const near = Math.max(0, Math.min(this.closest, Math.round(zoom)));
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
      for (const name of this.named) this.stamp(name);
      this.todo = todo.sort((a, b) => a[2] - b[2]); // those in the middle first
      this.done = this.written && !todo.length;
      if (!this.done) this.again();
    }

    /** How close the map can come. */
    get closest() {
      return this.world.streets ? STREET : CLOSEST;
    }

    /** Write a name in its place; one of a street, turned, around its middle. */
    stamp([drawn, x, y, turn]) {
      const { pen } = this;
      if (turn === undefined) return pen.drawImage(drawn, x, y);
      pen.save();
      pen.translate(x, y);
      pen.rotate((turn * Math.PI) / 180);
      pen.drawImage(drawn, -drawn.width / 2, -drawn.height / 2);
      pen.restore();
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
      if (this.done && this.writes && this.streetNames(...this.writes).length !== this.knew) {
        // Streets have come since the names were written, and they have names of their own.
        Object.assign(this, { written: false, done: false });
        return this.again();
      }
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
      for (const name of this.named) {
        const [drawn, x, y, turn] = name;
        const [before, after] = turn === undefined ? [0, 0] : [drawn.width / 2, drawn.width / 2]; // (however it is turned)
        if (x - before < left + wide && x + (after || drawn.width) > left && y - before < top + high && y + (after || drawn.height) > top) this.stamp(name);
      }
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
      const streets = this.world.streetsIn(zoom, x, y, x + 1, y + 1).map((at) => [at, this.world.street(at)]);
      if (streets.some(([, those]) => !those)) return "waits";
      const layers = square ? LAYERS.filter(([name, , from]) => zoom >= from && square.text[name]) : [];
      for (const [name, , , line] of layers) if (!this.world.path(square, name, line === undefined)) return "begun";
      const near = STREETS.filter(([, , from]) => zoom >= from);
      for (const [, those] of streets) {
        for (const [name, , , line] of near) if (those.text[name] && !this.world.path(those, name, line === undefined)) return "begun";
      }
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
      // From further away the built-up areas go on in the street maps as they are around them.
      const towns = zoom < 13 && layers.some(([name]) => name === "urban") && { path: this.world.path(square, "urban"), scale: (tile.width * inSquare) / units, left: -(x % inSquare) * tile.width, top: -(y % inSquare) * tile.width };
      for (const [at, those] of streets) this.paintStreets(pen, place, at, those, near, tile.width, towns);
      this.tiles.set(place.join("/"), tile);
      while (this.tiles.size > this.keep) this.tiles.delete(this.tiles.keys().next().value);
      return "drawn";
    }

    /** Draw the part of a street square that is in a tile, over what the coarser map has there. */
    paintStreets(pen, [zoom, x, y], [from, across, down], { text, paths }, layers, wide, towns) {
      if (!text.earth) return;
      const size = wide * 2 ** (zoom - from); // of the square, in the tile's pixels
      const [left, top] = [(across / 2 ** (from - zoom) - x) * wide, (down / 2 ** (from - zoom) - y) * wide];
      pen.save();
      pen.setTransform(1, 0, 0, 1, 0, 0);
      pen.beginPath();
      pen.rect(left, top, size, size);
      pen.clip();
      pen.fillStyle = this.colours.sea;
      pen.fillRect(left, top, size, size);
      const scale = size / UNITS;
      pen.setTransform(scale, 0, 0, scale, left, top);
      pen.lineJoin = pen.lineCap = "round";
      const pixel = this.dense / scale;
      const width = (thin, thick) => thin * (thick / thin) ** ((zoom - 12) / 5);
      const there = layers.filter(([name]) => paths[name]);
      // The edges of all the streets first, so that they are open where they meet.
      const edges = there.find(([, , , , , , edge]) => edge);
      for (const layer of there) {
        const [name, colour, , thin, thick, dashes, , afar] = layer;
        if (layer === edges && zoom >= 13) {
          for (const [each, , , a, b, , edge] of there) {
            if (!edge) continue;
            pen.strokeStyle = this.colours[edge];
            pen.lineWidth = (width(a, b) + 1.6) * pixel;
            pen.stroke(paths[each].path);
          }
        }
        if (thin === undefined) {
          pen.fillStyle = this.colours[colour];
          pen.fill(paths[name].path);
          if (name === "earth" && towns) {
            pen.setTransform(towns.scale, 0, 0, towns.scale, towns.left, towns.top);
            pen.fillStyle = this.colours.urban;
            pen.fill(towns.path, "evenodd");
            pen.setTransform(scale, 0, 0, scale, left, top);
          }
          continue;
        }
        pen.strokeStyle = this.colours[(zoom < 13 && afar) || colour];
        pen.lineWidth = width(thin, thick) * pixel;
        pen.lineCap = dashes ? "butt" : "round";
        pen.setLineDash((dashes || []).map((dash) => dash * pixel));
        pen.stroke(paths[name].path);
        pen.setLineDash([]);
      }
      pen.restore();
    }

    // --- names ---

    /** Which names are on the map, and where: countries from afar, towns from nearer by, the more
     * important first; none over another. A name is slow the first time: when they took their time, the
     * others have their place kept, and it answers false. */
    write({ x, y, zoom }, width, height) {
      const { names } = this.world;
      const { dense } = this;
      Object.assign(this, { named: [], knew: 0 });
      if (!names) return true;
      const until = performance.now() + TIME;
      let all = true;
      const scale = TILE * 2 ** zoom;
      const taken = [];
      const free = (...boxes) => {
        for (const box of boxes) for (const other of taken) if (box[0] < other[2] && box[2] > other[0] && box[1] < other[3] && box[3] > other[1]) return false;
        return taken.push(...boxes);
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
      const near = this.streetNames({ x, y, zoom }, width, height);
      this.knew = near.length;
      if (near.length) all = this.writeStreets(near, { x, y, zoom }, width, height, free, until);
      if (zoom >= 3.5) {
        for (const [across, down, from, name, capital] of names.towns) {
          if (from > zoom || taken.length > 90) break;
          const [left, middle] = place(across, down);
          if (left < -80 || left > width + 10 || middle < -10 || middle > height + 10) continue;
          if (near.length && this.world.hasStreets(across / 1e6, down / 1e6)) continue; // (they have their own)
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

    /** The street squares on the screen that have been read. */
    streetNames({ x, y, zoom }, width, height) {
      if (!this.world.names) return [];
      const many = 2 ** Math.round(zoom);
      const [w, h] = [width, height].map((size) => size / 2 / (TILE * 2 ** zoom));
      const squares = this.world.streetsIn(Math.round(zoom), (x - w) * many, (y - h) * many, (x + w) * many, (y + h) * many);
      return squares.map((at) => [at, this.world.files.get(at.join("-"))]).filter(([, square]) => square);
    }

    /** The names of places, and of the streets along them where there is room; the larger first. */
    writeStreets(squares, { x, y, zoom }, width, height, free, until) {
      const scale = TILE * 2 ** zoom;
      const [places, streets] = [[], []];
      let all = true;
      for (const [[from, across, down], { text }] of squares) {
        const many = 2 ** from;
        const at = (right, below) => {
          const by = (across + right / UNITS) / many - x;
          return [(by - Math.round(by)) * scale + width / 2, ((down + below / UNITS) / many - y) * scale + height / 2];
        };
        const seen = ([left, top]) => left > -60 && left < width + 60 && top > -20 && top < height + 20;
        for (const [right, below, rank, name] of text.places || []) {
          const middle = at(right, below);
          if (seen(middle) && (rank >= 20 || zoom >= 13)) places.push([rank, name, ...middle]);
        }
        if (zoom < 13.5) continue;
        for (const [right, below, turn, long, rank, name] of text.streets || []) {
          if (rank < 2 && zoom < 14.6) continue;
          const middle = at(right, below);
          if (seen(middle)) streets.push([rank, (long / UNITS / many) * scale, name, turn, ...middle]);
        }
      }
      places.sort((a, b) => b[0] - a[0]);
      for (const [rank, name, left, middle] of places) {
        const town = rank >= 20;
        const word = this.word(name, town ? "name" : "country", town ? 13 : 11, 600, until);
        const half = word.wide / 2;
        if (!free([left - half - 6, middle - 10, left + half + 6, middle + 10])) continue;
        if (word.drawn) this.named.push([word.drawn, Math.round((left - half - EDGE) * this.dense), Math.round(middle * this.dense - word.drawn.height / 2)]);
        else all = false;
      }
      streets.sort((a, b) => b[0] - a[0] || b[1] - a[1]);
      for (const [, long, name, turn, left, middle] of streets) {
        if (long < name.length * 4) continue; // (it is not going to fit)
        const word = this.word(name, "name", 11, 400, until);
        if (word.wide > long) continue;
        const angle = (turn * Math.PI) / 180;
        // A turned name is a row of small boxes for the others to keep clear of.
        const steps = Math.max(1, Math.ceil(word.wide / 14));
        const boxes = Array.from({ length: steps }, (_, k) => {
          const along = ((k + 0.5) / steps - 0.5) * word.wide;
          return [left + along * Math.cos(angle), middle + along * Math.sin(angle)];
        }).map(([a, b]) => [a - 8, b - 8, a + 8, b + 8]);
        if (!free(...boxes)) continue;
        if (word.drawn) this.named.push([word.drawn, Math.round(left * this.dense), Math.round(middle * this.dense), turn]);
        else all = false;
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
  Object.assign(Chart, { unpack, CLOSEST, STREET });
})(typeof window === "undefined" ? globalThis : window);
