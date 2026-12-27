// Songs are taken from a list with the mouse, and let go on a playlist on the left, or where a new one is made.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make, icon } = qaudio;
  const EDGE = 34; // pixels at the ends of the left side: there it scrolls

  /** Take some recordings along. `within`: they are on the playlist that is shown, and are moved there too. Nothing comes back
   * when no playlist can be seen, as on a telephone. */
  qaudio.carry = (page, store, rows, within = false) => {
    const { side } = page;
    const lists = page.names.get(store);
    const part = page.parts?.get(store) ?? side;
    const fresh = make("li.fresh", {}, make("span.entry", {}, make("span.text", {}, "New playlist …"), icon("add")));
    const label = make("div.carried", { "aria-hidden": "true" }, rows.length === 1 ? store.title(rows[0]) : qaudio.count(rows.length, store.said.words.recording));
    const takes = (entry) => lists.contains(entry) && !entry.matches(".itself") && !(within && entry.matches("[aria-current]"));
    let over; // the playlist it is above
    let last; // where the mouse was
    let scrolls;

    const mark = (entry) => {
      over?.classList.remove("over");
      over = entry;
      over?.classList.add("over");
      label.classList.toggle("fits", Boolean(over));
    };
    const move = ({ clientX, clientY }) => {
      last = { clientX, clientY };
      const at = document.elementFromPoint(clientX, clientY);
      const away = side.contains(at);
      const entry = away && at.closest(".entry");
      mark(entry && takes(entry) ? entry : undefined);
      label.style.transform = `translate(${clientX + 14}px, ${clientY + 10}px)`;
      label.hidden = within && !away;
      const { top, bottom } = side.getBoundingClientRect();
      const way = !away ? 0 : clientY < top + EDGE ? -1 : clientY > bottom - EDGE ? 1 : 0;
      cancelAnimationFrame(scrolls);
      if (way) scrolls = requestAnimationFrame(() => ((side.scrollTop += 7 * way), move(last)));
      return away;
    };
    /** `dropped`: it was let go, and not given up. */
    const end = (dropped) => {
      const onto = dropped && over;
      cancelAnimationFrame(scrolls);
      mark();
      for (const one of [label, fresh]) one.remove();
      part.classList.remove("taking");
      document.documentElement.classList.remove("carrying");
      if (onto) onto.dataset.list === undefined ? page.makeList(store, { rows }) : page.bring(store, store.lists.named(onto.dataset.list), rows);
    };

    part.classList.add("taking");
    document.documentElement.classList.add("carrying");
    lists.append(fresh);
    if (!lists.getClientRects().length) return end();
    document.body.append(label);
    return { move, end };
  };
})(typeof window === "undefined" ? globalThis : window);
