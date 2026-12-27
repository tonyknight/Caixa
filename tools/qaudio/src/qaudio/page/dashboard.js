// The first page's dashboard: what there is in the vault, and what of it was played most. All of it leads to what it speaks of.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;
  const TOP = 10;
  const capital = (word) => word[0].toUpperCase() + word.slice(1);
  /** `3 May 2025`, with the month cut short. */
  const short = (date) => qaudio.day(date).replace(/\p{L}+/u, (month) => month.slice(0, 3));

  /** One figure: what it is, the figure itself, and a word about it. */
  const figure = (name, said, ...more) => make("div.figure", {}, make("p.quiet", {}, name), make("p.said", {}, said), make("p.quiet", {}, more));

  function figures(page, store, years) {
    const { said, order, plays, length, added, heard, told, count } = store;
    const { recording } = said.words;
    const asks = (field, value, ...text) => make("a", { href: page.asks(store, field, value) }, ...text);
    const all = [];
    if (years.length) {
      const [first, last] = [years[0].value, years.at(-1).value];
      const [most] = qaudio.decades(years).sort((a, b) => b.count - a.count);
      all.push(figure("Years", first === last ? first : `${first}–${last}`, "most from the ", asks("year", most.years.join(".."), most.value)));
    }
    if (told.has("heard") && store.speech) {
      const [many, begun] = [order.filter((row) => heard[row]).length, store.speech.begun().length];
      if (many) all.push(figure("Heard", `${qaudio.number(many)} of ${qaudio.number(count)}`, begun ? `${qaudio.number(begun)} begun` : asks("heard", "no", "what is not")));
    } else if (told.has("plays")) {
      let [times, seconds, never] = [0, 0, 0];
      for (const row of order) {
        times += plays[row];
        seconds += plays[row] * length[row];
        if (!plays[row]) never++;
      }
      if (times) all.push(figure("Played", `${qaudio.number(times)} ${times === 1 ? "time" : "times"}`, `${qaudio.long(seconds)} of listening`));
      if (times && never) all.push(figure("Never played", qaudio.number(never), asks("plays", "0", `${Math.max(1, Math.round((100 * never) / count))}% of all ${recording[1]}`)));
    }
    const day = order.reduce((latest, row) => Math.max(latest, added[row]), 0);
    if (day) {
      const year = Math.floor(day / 10000);
      const many = order.filter((row) => Math.floor(added[row] / 10000) === year).length;
      all.push(figure("Last added", short(day), asks("added", String(year), `${qaudio.count(many, recording)} in ${year}`)));
    }
    const kinds = qaudio.among(store, order, "format").filter(({ value }) => value);
    if (kinds.length) {
      const [first, ...others] = kinds;
      const some = others.slice(0, 2).map(({ value }) => qaudio.kindOf(value));
      all.push(figure("Files", qaudio.kindOf(first.value), others.length ? [asks("format", first.value, `${Math.min(99, Math.round((100 * first.count) / count))}%`), ", then ", some.join(" and ")] : `all ${recording[1]}`));
    }
    return make("div.figures", {}, all);
  }

  /** How many there are of each year, side by side. The mouse or the arrows tell the number, and a click leads there. */
  function chart(page, store, years) {
    const spread = qaudio.spread(years);
    if (!spread) return null;
    const { recording } = store.said.words;
    const { most, groups, step } = spread;
    const address = ({ years: [from, to] }) => page.asks(store, "year", from === to ? String(from) : `${from}..${to}`);
    const said = ({ name, count }) => `${name}: ${qaudio.count(count, recording)}`;
    const about = new Map(); // a bar's element -> what it is of
    const bar = (one) => {
      if (!one.count) return make("i");
      const [size, highest] = [one.count / most, one.count === most && !groups.found];
      if (highest) groups.found = true;
      const inside = make("span");
      inside.style.height = `${size * 100}%`;
      const element = make("a.col", { href: address(one), tabindex: highest ? "0" : "-1", "aria-label": said(one), "data-hold": `bar ${one.name}` }, highest && make("b", {}, qaudio.number(one.count)), inside);
      about.set(element, one);
      return element;
    };
    const tip = make("div.tip", { "aria-hidden": "true", hidden: true });
    const show = (element) => {
      const one = about.get(element);
      tip.hidden = !one;
      if (!one) return;
      tip.replaceChildren(make("strong", {}, qaudio.count(one.count, recording)), ` ${one.name}`);
      const [box, at] = [bars.getBoundingClientRect(), element.getBoundingClientRect()];
      const half = tip.offsetWidth / 2;
      tip.style.left = `${Math.max(half, Math.min(box.width - half, at.left + at.width / 2 - box.left))}px`;
    };
    const key = (event) => {
      const step = { ArrowLeft: -1, ArrowRight: 1, Home: -Infinity, End: Infinity }[event.key];
      const all = [...about.keys()];
      const at = all.indexOf(event.target.closest(".col"));
      if (!step || at < 0 || event.altKey || event.ctrlKey || event.metaKey) return;
      event.preventDefault();
      const next = all[Math.max(0, Math.min(all.length - 1, at + step))];
      [all[at].tabIndex, next.tabIndex] = [-1, 0];
      next.focus();
    };
    const bars = make(`div.bars${groups.length > 7 ? ".many" : ""}`, {
      role: "group", "aria-label": `${capital(recording[1])} by ${step === 1 ? "year" : step === 10 ? "decade" : "century"}`, onkeydown: key,
      onpointerover: ({ target }) => show(target.closest(".col")), onpointerleave: () => show(), onfocusin: ({ target }) => show(target.closest(".col")), onfocusout: () => show(),
    }, groups.map((one) => make("div.ten", {}, make("div.those", {}, one.bars.map(bar)), one.count ? make("a.when", { href: address(one), "aria-label": said(one) }, one.name) : make("span.when.quiet", {}, one.name))), tip);
    const without = store.count - years.reduce((all, { count }) => all + count, 0);
    const head = make("h2", {}, `${capital(recording[1])} by ${step === 1 ? "year" : step === 10 ? "decade" : "century"}`, without > 0 && make("a.all", { href: page.asks(store, "missing", "year") }, `${qaudio.number(without)} without a year`));
    return make("section.card.spread", {}, head, bars);
  }

  /** Those with the most, one beneath the other, each with a bar as long as its share of the first one's. */
  function ranks(page, store, title, field, address, picture) {
    const { by, top } = qaudio.top(store, field, TOP);
    if (top.length < 2) return null;
    const words = by === "plays" ? ["play", "plays"] : store.said.words.recording;
    const line = (one) => {
      const bar = make("span.long", {});
      bar.style.width = `${(one.many / top[0].many) * 100}%`;
      return make("li", {}, make("a", { href: address(one), "aria-label": `${one.value}, ${qaudio.count(one.many, words)}` }, picture?.(one), make("span.words", {}, make("span.name", {}, one.value), make("span.n", {}, qaudio.number(one.many)), bar)));
    };
    return { by, element: make("section.card", {}, make("h2", {}, title, make("span.quiet", {}, `by ${words[1]}`)), make("ol.ranks", {}, top.map(line))) };
  }

  /** The dashboard, as blocks of the page: the figures, and all the rest. There is none while the vault is read, or when it is empty. */
  qaudio.dashboard = (page, store) => {
    if (!store.whole || !store.count) return [[], []];
    const { said } = store;
    const years = qaudio.among(store, store.order, "year");
    const asks = (field) => ({ value }) => page.asks(store, field, value);
    const portrait = ({ place }) => store.portrait(place);
    const who = ranks(page, store, `Top ${said.words.centre[1]}`, said.centre, ({ value }) => page.address(store, { [said.centre]: value }), portrait);
    const albums = said.centre !== "show" && ranks(page, store, "Top albums", "album", ({ place }) => page.albumAddress(store, place), ({ place, value }) => qaudio.picture(store.picture(store.albums.cover[place]), value));
    const stations = said.views.includes("stations") && ranks(page, store, "Top stations", "station", asks("station"));
    const genres = ranks(page, store, "Top genres", "genre", asks("genre"));
    if (who) who.element.classList.add(said.centre === "show" ? "shows" : "people");
    const tops = [who, albums?.by === "plays" && albums, stations, genres].filter(Boolean).map(({ element }) => element);
    const most = said.centre === "show" ? [] : qaudio.most(store, store.order, TOP);
    const rest = [
      chart(page, store, years),
      tops.length > 0 && make("div.tops", {}, tops),
      ...(most.length >= 5 ? [make("h2", {}, "Played most"), new qaudio.List(page, store, most, { columns: ["place", "title", "artist", "album", "plays", "length"], name: "Played most" })] : []),
    ];
    return [[figures(page, store, years)], rest.filter(Boolean)];
  };
})(typeof window === "undefined" ? globalThis : window);
