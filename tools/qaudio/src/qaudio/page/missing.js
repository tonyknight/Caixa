// Who has no photo or no text, and why: as `qaudio lookup --missing` says it, with the service (the Rules, section 14).
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;

  /** The list of them: those without a photo, or with `sort=text` those without a text. */
  qaudio.missing = (page, store, state) => {
    const title = "What's missing";
    const say = (...text) => ({ title, blocks: [qaudio.heading(title), make("div.nothing", {}, text.map((one) => make("p", {}, one)))] });
    if (!store.service) return say("Open the vault with the service to see it: qaudio serve", "Without it, this says it: qaudio lookup --missing");
    if (!store.missing) {
      store.asksMissing ??= store.service.ask({ missing: true }).then(
        ({ missing }) => (store.missing = missing),
        (error) => (store.missing = { wrong: error.message }),
      ).then(() => {
        store.asksMissing = undefined;
        if (page.store === store && page.state.view === "missing") page.follow(true);
      });
      return page.waiting();
    }
    if (store.missing.wrong) {
      const why = store.missing.wrong;
      store.missing = undefined; // (it is asked again the next time)
      return say(why);
    }
    const what = state.sort === "text" ? "text" : "photo";
    const { words } = store.said;
    store.places ??= new Map(store.names.name.map((name, place) => [name, place]));
    if (!store.missing.seen?.isConnected) for (const group of store.missing.photo) group.names = group.names.filter((name) => !store.names.picture.has(store.places.get(name))); // (who got one while the list is open stays where they are)
    const groups = store.missing[what].map((group) => ({ ...group, places: group.names.map((name) => store.places.get(name)).filter((place) => place !== undefined) })).filter(({ places }) => places.length);
    const without = (places) => (what === "photo" ? places.filter((place) => !store.names.picture.has(place)) : places).length; // (some got one meanwhile)
    const many = groups.reduce((all, { places }) => all + without(places), 0);
    const ways = [["", "No photo"], ["text", "No text"]];
    const block = ({ why, title, about, places }) => [
      make("h2.with", {}, title, make("span.quiet", {}, qaudio.number(without(places)))),
      make("p.why", {}, about, why === "check" && [" ", make("a", { href: page.address(store, { view: "check" }) }, "Choose now")]),
      qaudio.tiles(page, places.length, title, (k) => (what === "photo" ? qaudio.withPhoto(page, store, places[k], qaudio.person(page, store, places[k]), true) : qaudio.person(page, store, places[k]))),
    ];
    const none = make("div.nothing", {}, make("p", {}, `Every ${words.centre[0]} here has a ${what}.`));
    store.missing.seen = qaudio.heading(title, null, `${qaudio.count(many, words.centre)} without a ${what}`);
    const drop = what === "photo" && groups.length > 0 && make("p.quiet.hint", {}, "To add one, drop a picture onto the ", words.centre[0], ", or choose a file with the button on it.");
    return { title, blocks: [store.missing.seen, ...(drop ? [drop] : []), qaudio.orders(page, store, state, ways), ...(groups.length ? groups.flatMap(block) : [none])] };
  };
})(typeof window === "undefined" ? globalThis : window);
