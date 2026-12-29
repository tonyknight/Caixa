// The page above several vaults: what each has, beside each other. Each keeps its own search and queue, so that entertainment
// and home videos never mix.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;

  /** A vault's name above what is shown of it, what there is, and the way to all of it. */
  function head(page, store, state, said, all) {
    const href = page.address(store, state);
    return make("h2.with.whole", {}, make("a", { href }, store.folder), make("span.quiet", {}, said), make("a.all", { href, "aria-label": all }, "All of it"));
  }

  /** A vault on the first page: what one goes on with, watched lately, or is new; else everyone, or the years. */
  function part(page, store) {
    const top = head(page, store, {}, qvideo.holds(store), `All of ${store.folder}`);
    if (store.broken) return [top, make("p.quiet", { role: "alert" }, store.broken)];
    if (!store.whole) return [top, make("p.quiet", { role: "status" }, "Reading…")];
    if (!store.count) return [top, make("p.quiet", {}, `There are no ${store.said.words.video[1]} in it yet.`)];
    const [title, block] = qvideo.first(page, store, (title) => `${store.folder}: ${title.toLowerCase()}`);
    return [top, make("p.quiet.shelf", {}, title), block];
  }

  /** What a query finds in one of the vaults: who, and the first videos. Played from here, all that was found is in the queue. */
  function found(page, store, q, rows) {
    return [
      head(page, store, { q }, qvideo.count(rows.length, store.said.words.video), `All of it in ${store.folder}`),
      ...qvideo.whoIn(page, store, rows, (title) => `${store.folder}: ${title.toLowerCase()}`),
      new qvideo.Grid(page, store, rows, { name: store.folder, lines: 2 }),
    ];
  }

  function search(page, { q }) {
    const { stores, library } = page;
    const parts = qvideo.query.parse(q);
    const read = stores.filter(({ whole }) => whole);
    if (!read.length) return page.waiting();
    const results = read.map((store) => [store, store.search.find(parts)]);
    const [some, none] = [results.filter(([, rows]) => rows.length), results.filter(([, rows]) => !rows.length)];
    const [title, kind] = qvideo.asked(some[0]?.[0] ?? read[0], parts);
    const reading = read.length < stores.filter(({ broken }) => !broken).length;
    const said = reading ? "Reading …" : !some.length ? "Nothing was found." : none.length ? `Nothing in ${none.map(([{ folder }]) => folder).join(", ")}` : null;
    return { title, blocks: [qvideo.heading(title, kind ?? library, said), ...some.flatMap(([store, rows]) => found(page, store, q, rows))] };
  }

  /** What an address without a vault shows. */
  qvideo.viewAll = (page, state) => {
    const { stores, gone, library } = page;
    if (state.q) return qvideo.reading(() => search(page, state));
    const top = qvideo.heading(library, null, qvideo.count(stores.length, ["vault", "vaults"]));
    return { title: "", blocks: [top, ...stores.flatMap((store) => part(page, store)), ...gone.map((why) => make("p.quiet", {}, why))] };
  };
})(typeof window === "undefined" ? globalThis : window);
