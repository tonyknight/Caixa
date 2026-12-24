// The page: its parts put together, once the index has been read.
(function (root) {
  "use strict";
  const qfoto = root.qfoto;
  const { make } = qfoto;
  const DATA = ".qfoto/gallery/data";

  async function begin() {
    const said = qfoto.said();
    if (!said) return sorry("The gallery's data could not be read.");
    const store = new qfoto.Store(said.photos);
    const middle = make("main.middle");
    const count = make("span.count", { role: "status" }, "Reading…");
    const size = make("input", { type: "range", min: "80", max: "480", step: "10", "aria-label": "Size of the photos" });
    const order = make("button.button", { type: "button" }, "Newest first");
    document.body.append(
      make("div.page", {},
        make("header.bar", {}, make("h1.title", {}, said.title), count, make("span.space"), order, make("label.size", {}, "Size", size)),
        make("div.body", {}, middle)),
    );
    try {
      // The pieces are asked for at the same time and joined in their own order.
      const pieces = said.pieces.map(([number, mark]) => qfoto.load(`${DATA}/photos-${number}.js?${mark}`, `piece ${number}`));
      for (const piece of pieces) store.add(await piece);
    } catch (error) {
      return sorry(`${error.message}. The gallery can be made again with: qfoto scan`);
    }
    store.finish();
    const grid = new qfoto.Grid(middle, store, said);
    size.value = qfoto.remember("size") || 200;
    grid.height = Number(size.value);
    size.addEventListener("input", () => {
      grid.size(Number(size.value));
      qfoto.remember("size", grid.height);
    });
    let oldest = false;
    const show = () => {
      grid.show(oldest ? store.byDate.toReversed() : store.byDate);
      order.textContent = oldest ? "Oldest first" : "Newest first";
      count.textContent = store.count === 1 ? "1 photo" : `${qfoto.number(store.count)} photos`;
    };
    order.addEventListener("click", () => ((oldest = !oldest), show()));
    show();
    qfoto.gallery = { store, grid };
    root.dispatchEvent(new Event("qfoto ready"));
  }

  function sorry(message) {
    document.body.append(make("div.nothing", { role: "alert" }, message));
  }

  begin();
})(window);
