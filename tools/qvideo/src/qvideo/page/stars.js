// The stars of a video. Where the service keeps them, one can give some; a page from a folder shows those there are.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;
  const MOST = 5;

  const drawn = (many) => "★".repeat(Math.floor(many)) + (many % 1 ? "½" : "");

  /** Those of a video that is looked at; nothing where there are none, and none can be given. */
  qvideo.rating = (page, store, row) => {
    const many = store.stars[row];
    if (!store.service) return many > 0 && make("p.rating", { role: "img", "aria-label": `${many} of ${MOST} stars` }, drawn(many));
    const star = (k) => make(`button${k <= many ? ".given" : ""}`, { type: "button", "aria-label": k === 1 ? "1 star" : `${k} stars`, "aria-pressed": String(k === Math.floor(many)), title: k === many ? "Take the stars away" : "", onclick: () => page.give(store, [row], k === store.stars[row] ? 0 : k) }, k <= many ? "★" : "☆");
    return make("div.rating", { role: "group", "aria-label": "Stars" }, Array.from({ length: MOST }, (_, k) => star(k + 1)));
  };

  /** Ask how many. */
  qvideo.askStars = (page, store, rows, at) => {
    const now = rows.every((row) => store.stars[row] === store.stars[rows[0]]) ? store.stars[rows[0]] : -1;
    qvideo.menu([5, 4, 3, 2, 1, 0].map((many) => [many ? drawn(many) : "No stars", () => page.give(store, rows, many), many === now]), at);
  };
})(typeof window === "undefined" ? globalThis : window);
