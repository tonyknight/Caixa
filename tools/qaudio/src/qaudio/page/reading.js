// Reading a vault: its files, in the order in which something can be shown. What comes with it, its search, its playlists and
// its queue, is kept beside what is known of it, as each vault of a library has its own.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});

  /** Read it. Told of on the way: `first()`, everyone and the albums are there; `whole()`, every recording is; `everyone()`, what players,
   * conductors and all others did. */
  qaudio.read = async (store, { first, whole, everyone, tell }) => {
    const { said } = store;
    const service = (store.service = qaudio.served === "changes" ? new qaudio.Service(store, tell) : null);
    const at = (name, mark) => `${store.base}.qaudio/page/data/${name}.js?${mark}`;
    const early = [qaudio.load(at("names", said.names)), qaudio.load(at("albums", said.albums))];
    const lists = qaudio.load(at("playlists", said.playlists));
    const listening = said.listening.map(([number, mark]) => [number, qaudio.load(at(`listening/${number}`, mark))]);
    const pieces = said.songs.map(([number, mark]) => qaudio.load(at(`songs/${number}`, mark)));
    for (const one of [lists, ...pieces, ...listening.map(([, piece]) => piece)]) one.catch(() => {}); // (told of when it is its turn)
    const [names, albums] = await Promise.all(early);
    store.setNames(names);
    store.setAlbums(albums);
    first();
    for (const piece of pieces) store.add(await piece);
    const place = new Map(said.songs.map(([number], k) => [number, k]));
    for (const [number, piece] of listening) store.addListening(place.get(number), await piece);
    store.finish();
    const [episodes, own] = [`episodes ${said.vault}`, `lists ${said.vault}`];
    if (said.play.go_on) store.speech = new qaudio.Speech(store, service?.left ?? qaudio.remember(episodes), (changes) => (service ? service.places(changes) : qaudio.remember(episodes, { ...qaudio.remember(episodes), ...changes })));
    service?.remind();
    store.search = new qaudio.Search(store);
    store.lists = store.search.lists = new qaudio.Lists(store, (await lists).lists, qaudio.remember(own), (kept) => {
      qaudio.remember(own, kept);
      if (kept.length) service?.soon();
    }, service);
    store.lists.search = store.search;
    store.suggestions = new qaudio.Suggestions(store.search);
    whole();
    if (service?.waits) service.soon();
    // (not by title: that takes a fifth of a second at once, and is done for whoever asks for it)
    const orders = said.columns.filter((column) => column !== "title" && qaudio.sort.read(column)).map((column) => () => qaudio.sort.sorted(store, store.order, column));
    store.search.prepare([...store.suggestions.work, ...orders]);
    for (const [number, mark] of said.credits) store.addCredits(place.get(number), await qaudio.load(at(`credits/${number}`, mark)));
    store.search.forget("with");
    everyone();
  };

  /** The vaults a page shows: `{ stores, title, gone }`. That of one vault is in its folder; above several stands the page of a
   * library, which names them. `gone`: those that are not there any more, or were written by another qaudio, and why. */
  qaudio.vaults = async (above) => {
    const manifest = ".qaudio/page/data/manifest.js";
    if (!above) return { stores: [new qaudio.Store(await qaudio.load(manifest))], title: "", gone: [] };
    const { title, vaults, version } = await qaudio.load(".qaudio/library.js");
    const gone = [];
    const found = await Promise.all(
      vaults.map(async (folder) => {
        try {
          const said = await qaudio.load(`${qaudio.address(folder)}/${manifest}`);
          if (said.version === version) return new qaudio.Store(said, folder);
          gone.push([folder, `“${folder}” was written by another version of qaudio. This brings it up to date: qaudio scan`]);
        } catch (error) {
          gone.push([folder, `“${folder}” is not here any more.`]);
        }
        return null;
      }),
    );
    return { stores: found.filter(Boolean), title, gone: gone.map(([, why]) => why) };
  };
})(typeof window === "undefined" ? globalThis : window);
