// The first page's dashboard: what there is in the vault, and what of it was watched most. All of it leads to what it speaks of.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;
  const TOP = 10;
  const capital = (word) => word[0].toUpperCase() + word.slice(1);
  /** `3 May 2025`, with the month cut short. */
  const short = (date) => qvideo.day(date).replace(/\p{L}+/u, (month) => month.slice(0, 3));

  /** One figure: what it is, the figure itself, and a word about it. */
  const figure = (name, said, ...more) => make("div.figure", {}, make("p.quiet", {}, name), make("p.said", {}, said), make("p.quiet", {}, more));

  const KINDS = { mp4: "MP4", m4v: "M4V", mov: "MOV", mkv: "MKV", webm: "WebM", avi: "AVI", wmv: "WMV", flv: "FLV", mpg: "MPEG", mpeg: "MPEG" };
  const kindOf = (one) => KINDS[one] ?? one.toUpperCase();

  function figures(page, store, years) {
    const { said, order, plays, length, added, told, count } = store;
    const { video } = said.words;
    const asks = (field, value, ...text) => make("a", { href: page.asks(store, field, value) }, ...text);
    const all = [];
    if (years.length) {
      const [first, last] = [years[0].value, years.at(-1).value];
      const [most] = qvideo.decades(years).sort((a, b) => b.count - a.count);
      all.push(figure("Years", first === last ? first : `${first}–${last}`, "most from the ", asks("year", most.years.join(".."), most.value)));
    }
    if (told.has("plays")) {
      let [times, seconds, never] = [0, 0, 0];
      for (const row of order) {
        times += plays[row];
        seconds += plays[row] * length[row];
        if (!plays[row]) never++;
      }
      if (times) all.push(figure("Watched", `${qvideo.number(times)} ${times === 1 ? "time" : "times"}`, `${qvideo.long(seconds)} of watching`));
      if (times && never) all.push(figure("Never watched", qvideo.number(never), asks("plays", "0", `${Math.max(1, Math.round((100 * never) / count))}% of all ${video[1]}`)));
    }
    const day = order.reduce((latest, row) => Math.max(latest, added[row]), 0);
    if (day) {
      const year = Math.floor(day / 10000);
      const many = order.filter((row) => Math.floor(added[row] / 10000) === year).length;
      all.push(figure("Last added", short(day), asks("added", String(year), `${qvideo.count(many, video)} in ${year}`)));
    }
    const { tags } = qvideo.questions(store);
    if (tags.length) all.push(figure("To answer", qvideo.count(tags.length, ["tag", "tags"]), make("a", { href: page.address(store, { view: "questions" }) }, "who or what is it?")));
    const kinds = qvideo.among(store, order, "format").filter(({ value }) => value);
    if (kinds.length) {
      const [first, ...others] = kinds;
      const some = others.slice(0, 2).map(({ value }) => kindOf(value));
      all.push(figure("Files", kindOf(first.value), others.length ? [asks("format", first.value, `${Math.min(99, Math.round((100 * first.count) / count))}%`), ", then ", some.join(" and ")] : `all ${video[1]}`));
    }
    return make("div.figures", {}, all);
  }

  /** How many there are of each year, side by side. The mouse or the arrows tell the number, and a click leads there. */
  function chart(page, store, years) {
    const spread = qvideo.spread(years);
    if (!spread) return null;
    const { video } = store.said.words;
    const { most, groups, step } = spread;
    const address = ({ years: [from, to] }) => page.asks(store, "year", from === to ? String(from) : `${from}..${to}`);
    const said = ({ name, count }) => `${name}: ${qvideo.count(count, video)}`;
    const about = new Map(); // a bar's element -> what it is of
    const bar = (one) => {
      if (!one.count) return make("i");
      const [size, highest] = [one.count / most, one.count === most && !groups.found];
      if (highest) groups.found = true;
      const inside = make("span");
      inside.style.height = `${size * 100}%`;
      const element = make("a.col", { href: address(one), tabindex: highest ? "0" : "-1", "aria-label": said(one), "data-hold": `bar ${one.name}` }, highest && make("b", {}, qvideo.number(one.count)), inside);
      about.set(element, one);
      return element;
    };
    const tip = make("div.tip", { "aria-hidden": "true", hidden: true });
    const show = (element) => {
      const one = about.get(element);
      tip.hidden = !one;
      if (!one) return;
      tip.replaceChildren(make("strong", {}, qvideo.count(one.count, video)), ` ${one.name}`);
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
      role: "group", "aria-label": `${capital(video[1])} by ${step === 1 ? "year" : step === 10 ? "decade" : "century"}`, onkeydown: key,
      onpointerover: ({ target }) => show(target.closest(".col")), onpointerleave: () => show(), onfocusin: ({ target }) => show(target.closest(".col")), onfocusout: () => show(),
    }, groups.map((one) => make("div.ten", {}, make("div.those", {}, one.bars.map(bar)), one.count ? make("a.when", { href: address(one), "aria-label": said(one) }, one.name) : make("span.when.quiet", {}, one.name))), tip);
    const without = store.count - years.reduce((all, { count }) => all + count, 0);
    const head = make("h2", {}, `${capital(video[1])} by ${step === 1 ? "year" : step === 10 ? "decade" : "century"}`, without > 0 && make("a.all", { href: page.asks(store, "missing", "year") }, `${qvideo.number(without)} without a year`));
    return make("section.card.spread", {}, head, bars);
  }

  /** Those with the most, one beneath the other, each with a bar as long as its share of the first one's. */
  function ranks(page, store, title, field, address, picture) {
    const { by, top } = qvideo.top(store, field, TOP);
    if (top.length < 2) return null;
    const words = by === "plays" ? ["play", "plays"] : store.said.words.video;
    const line = (one) => {
      const bar = make("span.long", {});
      bar.style.width = `${(one.many / top[0].many) * 100}%`;
      return make("li", {}, make("a", { href: address(one), "aria-label": `${one.value}, ${qvideo.count(one.many, words)}` }, picture?.(one), make("span.words", {}, make("span.name", {}, one.value), make("span.n", {}, qvideo.number(one.many)), bar)));
    };
    return { by, element: make("section.card", {}, make("h2", {}, title, make("span.quiet", {}, `by ${words[1]}`)), make("ol.ranks", {}, top.map(line))) };
  }

  /** The dashboard, as blocks of the page: the figures, and all the rest. There is none while the vault is read, or when it is empty. */
  qvideo.dashboard = (page, store) => {
    if (!store.whole || !store.count) return [[], []];
    const years = qvideo.among(store, store.order, "year");
    const who = store.byDay
      ? [["Most often in them", "person"], ["Subjects", "subject"]].map(([title, field]) => ranks(page, store, title, field, ({ place }) => page.address(store, page.ofTag(store, place))))
      : [ranks(page, store, "Top artists", "artist", ({ value }) => page.address(store, { artist: value }), ({ place }) => store.portrait(place)), ranks(page, store, "Top genres", "genre", ({ value }) => page.asks(store, "genre", value))];
    if (who[0] && !store.byDay) who[0].element.classList.add("people");
    const tops = who.filter(Boolean).map(({ element }) => element);
    return [[figures(page, store, years)], [chart(page, store, years), tops.length > 0 && make("div.tops", {}, tops)].filter(Boolean)];
  };
})(typeof window === "undefined" ? globalThis : window);
