// Values with levels, as a tree: tags, places, cameras; and people, with one level. The left panel
// shows them, and the search box suggests them. Each knows how many photos it has, counting a photo
// once however many of its tags are beneath, and the shortest query that finds exactly those photos.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});

  class Tree {
    /** `field`: what it is called in a query. `levels(value)` gives a value's levels, from the top. */
    constructor(field, known, levels) {
      Object.assign(this, { field, known });
      this.nodes = []; // { name, key, up, below, at }
      this.leaf = []; // for each value of the list, its node; -1 when it has no level
      this.named = new Map(); // a name as it is compared -> the nodes with it
      this.top = [];
      const place = (this.place = new Map());
      for (const value of known.list) {
        let up = -1;
        for (const name of levels(value)) {
          const key = qfoto.same(name);
          const path = `${up}\n${key}`;
          let at = place.get(path);
          if (at === undefined) {
            at = this.nodes.push({ name, key, up, below: [], at: this.nodes.length }) - 1;
            place.set(path, at);
            (up < 0 ? this.top : this.nodes[up].below).push(at);
            if (!this.named.has(key)) this.named.set(key, []);
            this.named.get(key).push(at);
          }
          up = at;
        }
        this.leaf.push(up);
      }
    }

    /** The node with these levels, from the top; undefined for none. */
    find(levels) {
      return levels.reduce((up, name) => this.place.get(`${up}\n${qfoto.same(name)}`), -1);
    }

    /** How many of these photos each node has. `column` holds a photo's value, or its many values. */
    count(rows, column) {
      const { nodes, leaf } = this;
      const counts = new Uint32Array(nodes.length);
      if (!column.start) {
        for (let k = 0; k < rows.length; k++) if (column[rows[k]] >= 0) counts[leaf[column[rows[k]]]]++;
        // A node comes after the one above it, so going back through them adds each to all above.
        for (let at = nodes.length - 1; at >= 0; at--) if (nodes[at].up >= 0) counts[nodes[at].up] += counts[at];
        return counts;
      }
      const { start, values } = column;
      const last = new Int32Array(nodes.length).fill(-1);
      const up = Int32Array.from(nodes, (node) => node.up);
      for (let k = 0; k < rows.length; k++) {
        const row = rows[k];
        for (let v = start[row]; v < start[row + 1]; v++) {
          for (let at = leaf[values[v]]; at >= 0 && last[at] !== row; at = up[at]) (last[at] = row), counts[at]++;
        }
      }
      return counts;
    }

    /** A node's levels, from the top. */
    path(at) {
      const names = [];
      for (; at >= 0; at = this.nodes[at].up) names.unshift(this.nodes[at].name);
      return names;
    }

    /** What to write after `tag:` to find a node's photos and no others. A tag is written with the
     * levels above it, as people know it by them; a place or a camera only when its name is not enough. */
    value(at) {
      if (this.field === "person") return this.nodes[at].name;
      const path = this.path(at);
      const alike = this.named.get(this.nodes[at].key);
      const beneath = (other) => other >= 0 && (other === at || beneath(this.nodes[other].up));
      if ((this.field !== "tag" || path.length === 1) && alike.every(beneath)) return qfoto.query.nested([this.nodes[at].name]);
      const keys = path.map(qfoto.same);
      const also = (other) => {
        const names = this.path(other).map(qfoto.same);
        return other !== at && names.length > keys.length && names.slice(-keys.length).every((name, k) => name === keys[k]);
      };
      return qfoto.query.nested(path, path.length === 1 || alike.some(also));
    }
  }

  /** The trees of a library, made when they are first asked for. */
  class Trees {
    constructor(store) {
      this.store = store;
      this.made = {};
    }
    get(field) {
      const { store } = this;
      const [known, levels] = {
        person: [store.people, (name) => [store.persons?.name(name) ?? name]],
        tag: [store.paths, (path) => path.split("|").filter(Boolean)],
        place: [store.places, (place) => place.slice(0, 3).filter(Boolean)],
        camera: [store.cameras, (camera) => camera.filter(Boolean)],
        event: [store.events, (event) => [event]],
      }[field];
      return (this.made[field] ??= new Tree(field, known, levels));
    }
    column(field) {
      const { store } = this;
      return { person: store.who, tag: store.tags, place: store.place, camera: store.camera, event: store.event }[field];
    }
    count(field, rows) {
      return this.get(field).count(rows, this.column(field));
    }
  }

  Object.assign(qfoto, { Tree, Trees });
})(typeof window === "undefined" ? globalThis : window);
