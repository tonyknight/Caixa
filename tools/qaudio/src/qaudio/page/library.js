// The page above several vaults: what each has, beside each other.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;

  /** A vault on the first page: its name, and what one was listening to; or what is new, or everyone. */
  function part(page, store) {
    const { centre, recording } = store.said.words;
    const [shelf] = qaudio.shelves(page, store);
    const everyone = store.names ? store.centred() : [];
    const [title, many, draw] = shelf ?? [centre[1], everyone.length, (k) => qaudio.person(page, store, everyone[k])];
    const all = make("a.all", { href: page.address(store, {}), "aria-label": `All of ${store.folder}` }, "All of it");
    const head = make("h2.with.whole", {}, make("a", { href: page.address(store, {}) }, store.folder), make("span.quiet", {}, qaudio.facts(...qaudio.holds(store))), all);
    if (store.broken) return [head, make("p.quiet", { role: "alert" }, store.broken)];
    if (!store.whole) return [head, make("p.quiet", { role: "status" }, "Reading…")];
    return [head, ...(many ? [make("p.quiet.shelf", {}, title[0].toUpperCase() + title.slice(1)), qaudio.tiles(page, many, `${store.folder}: ${title}`, draw, { lines: 1 })] : [make("p.quiet", {}, `There are no ${recording[1]} in it yet.`)])];
  }

  /** What an address without a vault shows. */
  qaudio.viewAll = (page, state) => {
    const { stores, gone, library } = page;
    const top = qaudio.heading(library, null, qaudio.count(stores.length, ["vault", "vaults"]));
    return { title: "", blocks: [top, ...stores.flatMap((store) => part(page, store)), ...gone.map((why) => make("p.quiet", {}, why))] };
  };
})(typeof window === "undefined" ? globalThis : window);
