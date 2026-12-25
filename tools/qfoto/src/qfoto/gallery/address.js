// The page's address after the `#`: the query, the open photo, the order and the map. Links from other
// pages are written the same way: `index.html#photo=<fingerprint>`, `index.html#q=person:"Ana Silva"`.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const PLAIN = { q: "", photo: "", order: "newest", view: "photos" };

  /** `#q=beach+date:2019&photo=…` as what the page should show. What it does not know it leaves out. */
  function read(hash) {
    const state = { ...PLAIN };
    for (const pair of hash.replace(/^#/, "").split("&")) {
      const cut = pair.indexOf("=");
      const name = pair.slice(0, cut);
      if (cut < 0 || !Object.hasOwn(PLAIN, name)) continue;
      const value = pair.slice(cut + 1).replace(/\+/g, " ");
      try {
        state[name] = decodeURIComponent(value);
      } catch (error) {
        state[name] = value; // written by hand, with a % of its own
      }
    }
    if (state.order !== "oldest") state.order = PLAIN.order;
    if (state.view !== "map") state.view = PLAIN.view;
    return state;
  }

  /** The other way, as readable as an address can be. */
  function write(state) {
    const safe = (text) => encodeURIComponent(text).replace(/%20/g, "+").replace(/%3A/g, ":").replace(/%2C/g, ",").replace(/%2F/g, "/");
    const said = Object.keys(PLAIN).filter((name) => state[name] && state[name] !== PLAIN[name]);
    return `#${said.map((name) => `${name}=${safe(state[name])}`).join("&")}`;
  }

  qfoto.place = { read, write };
})(typeof window === "undefined" ? globalThis : window);
