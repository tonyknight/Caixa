// The page above several vaults: what each has, beside each other.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;
  const FIRST = 6; // recordings of each vault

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

  /** What a query finds in one of the vaults: who, and the first recordings. */
  function found(page, store, q, rows) {
    const { centre, words, columns } = store.said;
    const who = qaudio.among(store, rows, centre).sort((one, other) => other.count - one.count);
    const all = make("a.all", { href: page.address(store, { q }), "aria-label": `All of it in ${store.folder}` }, "All of it");
    const head = make("h2.with.whole", {}, make("a", { href: page.address(store, { q }) }, store.folder), make("span.quiet", {}, qaudio.count(rows.length, words.recording)), all);
    const people = qaudio.tiles(page, who.length, `${store.folder}: ${words.centre[1]}`, (k) => qaudio.person(page, store, who[k].place, who[k].count), { lines: 1 });
    return [head, ...(who.length ? [people] : []), new qaudio.List(page, store, rows.slice(0, FIRST), { columns, name: store.folder, all: rows })];
  }

  function search(page, { q }) {
    const { stores, library } = page;
    try {
      const parts = qaudio.query.parse(q);
      const read = stores.filter((store) => store.whole && !page.wantsLyrics(store, q));
      if (!read.length) return page.waiting();
      const results = read.map((store) => [store, store.search.find(parts)]);
      const [some, none] = [results.filter(([, rows]) => rows.length), results.filter(([, rows]) => !rows.length)];
      const [title, kind] = qaudio.asked(some[0]?.[0] ?? read[0], parts);
      const reading = read.length < stores.filter(({ broken }) => !broken).length;
      const said = reading ? "Reading …" : !some.length ? "Nothing was found." : none.length ? `Nothing in ${none.map(([{ folder }]) => folder).join(", ")}` : null;
      return { title, blocks: [qaudio.heading(title, kind ?? library, said), ...some.flatMap(([store, rows]) => found(page, store, q, rows))] };
    } catch (error) {
      return qaudio.misread(error);
    }
  }

  /** What an address without a vault shows. */
  qaudio.viewAll = (page, state) => {
    const { stores, gone, library } = page;
    if (state.q) return search(page, state);
    const top = qaudio.heading(library, null, qaudio.count(stores.length, ["vault", "vaults"]));
    return { title: "", blocks: [top, ...stores.flatMap((store) => part(page, store)), ...gone.map((why) => make("p.quiet", {}, why))] };
  };
})(typeof window === "undefined" ? globalThis : window);
