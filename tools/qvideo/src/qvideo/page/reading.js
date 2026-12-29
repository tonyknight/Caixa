// Reading a vault: its files, in the order in which something can be shown.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});

  /** Read it. Told of on the way: `first()`, everyone is there; `whole()`, every video is. */
  qvideo.read = async (store, { first, whole }) => {
    const { said } = store;
    const at = (name, mark) => `${store.base}.qvideo/page/data/${name}.js?${mark}`;
    const early = [qvideo.load(at("names", said.names)), qvideo.load(at("tags", said.tags))];
    const listening = said.listening.map(([number, mark]) => [number, qvideo.load(at(`listening/${number}`, mark))]);
    const pieces = said.videos.map(([number, mark]) => qvideo.load(at(`videos/${number}`, mark)));
    for (const one of [...pieces, ...listening.map(([, piece]) => piece)]) one.catch(() => {}); // (told of when it is its turn)
    const [names, tags] = await Promise.all(early);
    store.setNames(names);
    store.setTags(tags);
    first();
    for (const piece of pieces) store.add(await piece);
    const place = new Map(said.videos.map(([number], k) => [number, k]));
    for (const [number, piece] of listening) store.addListening(place.get(number), await piece);
    store.finish();
    store.search = new qvideo.Search(store);
    store.suggestions = new qvideo.Suggestions(store.search);
    store.search.prepare(store.suggestions.work);
    whole();
  };

  /** The vaults a page shows. */
  qvideo.vaults = async () => ({ stores: [new qvideo.Store(await qvideo.load(".qvideo/page/data/manifest.js"))], title: "", gone: [] });
})(typeof window === "undefined" ? globalThis : window);
