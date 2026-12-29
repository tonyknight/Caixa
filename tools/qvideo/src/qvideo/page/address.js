// The page's address after the `#`: what is shown, never what is playing. Links from other pages are
// written the same way: `index.html#video=<fingerprint>`, `#artist=The Paper Lanterns`, `#day=2004-07-04`,
// `#person=Ana Cruz`, `#subject=Lake House`.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const KNOWN = ["vault", "view", "artist", "year", "day", "person", "subject", "tag", "playlist", "video", "q", "sort"];

  /** `#artist=The+Paper+Lanterns&sort=year` as what the page should show. What it does not know it leaves out. */
  function read(hash) {
    const state = {};
    for (const pair of hash.replace(/^#/, "").split("&")) {
      const cut = pair.indexOf("=");
      const name = pair.slice(0, cut);
      if (cut < 0 || !KNOWN.includes(name)) continue;
      const value = pair.slice(cut + 1).replace(/\+/g, " ");
      try {
        state[name] = decodeURIComponent(value);
      } catch (error) {
        state[name] = value; // written by hand, with a % of its own
      }
      if (!state[name]) delete state[name];
    }
    return state;
  }

  /** The other way, as readable as an address can be, always in the same order. */
  function write(state) {
    const safe = (text) => encodeURIComponent(text).replace(/%20/g, "+").replace(/%3A/g, ":").replace(/%2C/g, ",").replace(/%2F/g, "/");
    return `#${KNOWN.filter((name) => state[name]).map((name) => `${name}=${safe(String(state[name]))}`).join("&")}`;
  }

  qvideo.place = { read, write };
})(typeof window === "undefined" ? globalThis : window);
