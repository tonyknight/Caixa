// Who did what, and with whom: for the pages of an artist and of an album.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const PLAYED = new Set(["artist", "guest", "performer", "conductor"]); // whoever was there when it was played
  const ORDER = "guest composer lyricist writer arranger performer conductor host cast director producer remixer engineer station".split(" ");
  const TITLES = { guest: "Guest on", cast: "Cast", station: "Station" };

  /** A role's name for a heading. */
  qaudio.roleOf = (role) => TITLES[role] ?? role[0].toUpperCase() + role.slice(1);

  const byRole = (a, b) => ORDER.indexOf(a.role) - ORDER.indexOf(b.role);

  /** Every part someone has in the vault but making their own: `{ role, details, rows }`, a role at a time. */
  qaudio.partsOf = (store, name) => {
    const found = new Map();
    const put = (row, role, detail) => {
      if (!ORDER.includes(role)) return;
      const one = found.get(role) ?? found.set(role, { role, details: new Set(), rows: new Set() }).get(role);
      one.rows.add(row);
      if (detail) one.details.add(detail);
    };
    const { parts, partsOf, count } = store;
    for (let row = 0; row < count; row++) for (let k = partsOf[row]; k < partsOf[row + 1]; k++) if (parts[k] >> 3 === name) put(row, qaudio.ROLES[parts[k] & 7]);
    store.everyCredit((row, other, role, detail) => other === name && put(row, role, detail));
    return [...found.values()].map(({ role, details, rows }) => ({ role, details: [...details], rows: [...rows] })).sort(byRole);
  };

  /** Who did what on some recordings: `{ role, who: [{ name, details, rows }] }`, those with the most first. */
  qaudio.partsIn = (store, rows) => {
    const found = new Map();
    for (const row of rows) {
      for (const { name, role, detail } of store.credits(row)) {
        if (!ORDER.includes(role)) continue;
        const who = found.get(role) ?? found.set(role, new Map()).get(role);
        const one = who.get(name) ?? who.set(name, { name, details: new Set(), rows: new Set() }).get(name);
        one.rows.add(row);
        if (detail) one.details.add(detail);
      }
    }
    return [...found].map(([role, who]) => ({ role, who: [...who.values()].map((one) => ({ ...one, details: [...one.details], rows: [...one.rows] })).sort((a, b) => b.rows.length - a.rows.length) })).sort(byRole);
  };

  /** Who someone played with, and on how many recordings, those with the most first. */
  qaudio.company = (store, name) => {
    const there = new Set(store.of(name));
    store.everyCredit((row, other, role) => other === name && PLAYED.has(role) && there.add(row));
    const many = new Map();
    for (const row of there) {
      const others = new Set(store.credits(row).filter(({ role }) => PLAYED.has(role)).map((one) => one.name));
      others.delete(name);
      for (const other of others) many.set(other, (many.get(other) ?? 0) + 1);
    }
    const { rank } = store.names;
    return [...many].map(([place, count]) => ({ place, count })).sort((a, b) => b.count - a.count || rank[a.place] - rank[b.place]);
  };

  /** The albums of others that someone is on. */
  qaudio.alsoOn = (store, name) => {
    const theirs = new Set(Array.from(store.of(name), (row) => store.album[row]));
    return Array.from(store.albums.order).filter((album) => theirs.has(album) && store.albums.of[album] !== name);
  };
})(typeof window === "undefined" ? globalThis : window);
