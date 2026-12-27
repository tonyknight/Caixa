// Who is it? The sources know several with the name of some artists and shows here. Only someone who knows the music can say which is
// meant: this is the list of them, with the service (the Rules, section 14).
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;
  const ENDS = {
    found: "Found. It is on the page.",
    nobody: "Nothing more is known there.",
    left: "Nothing is looked up about them.",
    waiting: "The sources do not answer now. That one is remembered, and asked about by the next: qaudio lookup",
    later: "Found. An import is running, and brings it to the page.",
  };

  /** Read who waits for an answer. `changed()`: there are some. */
  qaudio.askWho = async (store, changed) => {
    try {
      const { waiting } = await store.service.ask({ check: true });
      store.waiting = waiting.map((one) => ({ ...one, state: "" }));
      changed();
    } catch (error) {
      store.waiting = null; // (the page works without; the next time it is opened)
      store.unasked = error.message;
      if (qaudio.page?.state?.view === "check") changed();
    }
  };

  /** How many wait still. */
  qaudio.waiting = (store) => (store.waiting ?? []).filter(({ state }) => !state).length;

  /** One who is here, and who it could be. */
  function card(page, store, one) {
    const place = store.named(one.name);
    const element = make("section.which", { "aria-label": one.name });
    const answer = async (chosen) => {
      Object.assign(one, { state: "asked", wrong: "" });
      draw();
      page.countWho(store);
      try {
        const said = await store.service.ask({ who: { kind: one.kind, name: one.name, is: chosen } });
        one.state = said.state;
        store.missing = undefined; // (others lack something now)
        store.setPictures(place, said);
      } catch (error) {
        Object.assign(one, { state: "", wrong: error.message });
      }
      draw();
      page.countWho(store);
    };
    const draw = () => {
      const { albums, candidates, recordings, state, wrong } = one;
      const here = albums.length ? `Here: ${albums.slice(0, 4).join(", ")}${albums.length > 4 ? " …" : ""}` : qaudio.count(recordings, store.said.words.recording);
      const line = ({ id, name, said, page: address }) =>
        make("li", {}, make("div", {}, make("p.name", {}, name), make("p.quiet", {}, said.join(" · ")), make("a.quiet", { href: address, target: "_blank", rel: "noreferrer" }, new URL(address).hostname.includes("wikidata") ? "Wikidata" : "MusicBrainz")),
          make("button.button", { type: "button", onclick: () => answer(id), "aria-label": `This one: ${[name, ...said].join(", ")}` }, "This one"));
      element.replaceChildren(
        make("header", {}, place >= 0 ? store.portrait(place) : qaudio.picture(undefined, one.name), make("div", {}, make("h2", {}, place >= 0 ? make("a", { href: page.address(store, { [store.said.centre]: one.name }) }, one.name) : one.name), make("p.quiet", {}, here))),
        ...(state
          ? [make("p.quiet", { role: "status" }, state === "asked" ? "Looking it up …" : ENDS[state])]
          : [make("ul", {}, candidates.map(line)), make("div.actions", {}, make("button.button", { type: "button", onclick: () => answer(null) }, "None of them"), wrong && make("p.wrong", { role: "alert" }, wrong))]));
    };
    draw();
    return element;
  }

  /** The list of them. */
  qaudio.checking = (page, store) => {
    const all = store.waiting;
    const title = "To check";
    if (all === undefined && store.service) return page.waiting();
    const say = (text) => ({ title, blocks: [qaudio.heading(title), make("div.nothing", {}, make("p", {}, text))] });
    if (!store.service) return say("Open the vault with the service to choose: qaudio serve");
    if (!all) return say(store.unasked);
    if (!all.length) return say("There is nobody to choose here.");
    store.cards ??= new Map(); // (they stay as they are while one looks elsewhere)
    const cards = all.map((one) => store.cards.get(one) ?? store.cards.set(one, card(page, store, one)).get(one));
    return { title, blocks: [qaudio.heading(title, null, "The sources know several with these names. Which one do you have?"), make("div.to-check", {}, cards)] };
  };
})(typeof window === "undefined" ? globalThis : window);
