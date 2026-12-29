// Reading a vault: its files, in the order in which something can be shown.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});

  /** Read it. Told of on the way: `first()`, everyone is there; `whole()`, every video is. */
  qvideo.read = async (store, { first, whole, tell }) => {
    const { said } = store;
    const service = (store.service = qvideo.served === "changes" ? new qvideo.Service(store, tell) : null);
    const at = (name, mark) => `${store.base}.qvideo/page/data/${name}.js?${mark}`;
    const early = [qvideo.load(at("names", said.names)), qvideo.load(at("tags", said.tags))];
    const listening = said.listening.map(([number, mark]) => [number, qvideo.load(at(`listening/${number}`, mark))]);
    const lists = qvideo.load(at("playlists", said.playlists));
    const pieces = said.videos.map(([number, mark]) => qvideo.load(at(`videos/${number}`, mark)));
    for (const one of [lists, ...pieces, ...listening.map(([, piece]) => piece)]) one.catch(() => {}); // (told of when it is its turn)
    const [names, tags] = await Promise.all(early);
    store.setNames(names);
    store.setTags(tags);
    first();
    for (const piece of pieces) store.add(await piece);
    const place = new Map(said.videos.map(([number], k) => [number, k]));
    for (const [number, piece] of listening) store.addListening(place.get(number), await piece);
    store.finish();
    service?.remind();
    store.search = new qvideo.Search(store);
    const own = `lists ${said.vault}`; // those that are only in this browser
    store.lists = store.search.lists = new qvideo.Lists(store, (await lists).lists, qvideo.remember(own), (kept) => {
      qvideo.remember(own, kept);
      if (kept.length) service?.soon();
    }, service);
    store.lists.search = store.search;
    store.suggestions = new qvideo.Suggestions(store.search);
    store.search.prepare(store.suggestions.work);
    whole();
    if (service?.waits) service.soon();
  };

  /** The vaults a page shows: `{ stores, title, gone }`. That of one vault is in its folder; above several stands the page of a
   * library, which names them. `gone`: those that are not there any more, or were written by another qvideo, and why. */
  qvideo.vaults = async (above) => {
    const manifest = ".qvideo/page/data/manifest.js";
    if (!above) return { stores: [new qvideo.Store(await qvideo.load(manifest))], title: "", gone: [] };
    const { title, vaults, version } = await qvideo.load(".qvideo/library.js");
    const found = await Promise.all(
      vaults.map(async (folder) => {
        try {
          const said = await qvideo.load(`${qvideo.address(folder)}/${manifest}`);
          return said.version === version ? new qvideo.Store(said, folder) : `“${folder}” was written by another version of qvideo. This brings it up to date: qvideo scan`;
        } catch (error) {
          return `“${folder}” is not here any more.`;
        }
      }),
    );
    const isText = (one) => typeof one === "string";
    return { stores: found.filter((one) => !isText(one)), title, gone: found.filter(isText) };
  };
})(typeof window === "undefined" ? globalThis : window);
