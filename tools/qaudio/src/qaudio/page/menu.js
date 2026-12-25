// A small menu, where one asked for it: with a click, the right button of the mouse, or the menu key.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make } = qaudio;
  let open = null;

  /** Show a menu. `items` are `[text, what it does]`, or `[text, an address]`; nothing for a line between them. A third,
   * true or false: whether it is the one that is chosen now.
   * `at` is a place, `{ x, y }`, or the element it belongs to. */
  qaudio.menu = (items, at) => {
    open?.close();
    const before = document.activeElement;
    const all = items.map((item) => {
      if (!item) return make("li.between", { role: "separator" });
      const [text, does, chosen] = item;
      const about = { role: chosen === undefined ? "menuitem" : "menuitemradio", tabindex: "-1", "aria-checked": chosen === undefined ? undefined : String(chosen) };
      return make("li", { role: "none" }, typeof does === "string" ? make("a", { ...about, href: does }, text) : make("button", { ...about, type: "button", onclick: () => (close(), does()) }, text));
    });
    const element = make("ul.menu", { role: "menu" }, all);
    const lines = [...element.querySelectorAll("[role^=menuitem]")];
    document.body.append(element);
    const { left, right, bottom, top } = at instanceof Element ? at.getBoundingClientRect() : { left: at.x, right: at.x, bottom: at.y, top: at.y };
    const { width, height } = element.getBoundingClientRect();
    const x = at instanceof Element && right > innerWidth / 2 ? right - width : left;
    element.style.left = `${Math.max(8, Math.min(x, innerWidth - width - 8))}px`;
    element.style.top = `${bottom + height + 8 > innerHeight ? Math.max(8, top - height) : bottom}px`;

    const close = () => {
      if (open?.close !== close) return;
      open = null;
      element.remove();
      for (const [name, does] of ways) document.removeEventListener(name, does, true);
      if (document.activeElement === document.body || element.contains(document.activeElement)) before?.focus?.({ preventScroll: true });
    };
    const ways = [
      ["pointerdown", (event) => element.contains(event.target) || close()],
      ["wheel", (event) => element.contains(event.target) || close()],
      ["keydown", (event) => {
        const now = lines.indexOf(document.activeElement);
        const to = { ArrowDown: now + 1, ArrowUp: now - 1, Home: 0, End: lines.length - 1 }[event.key];
        if (to !== undefined) lines[(to + lines.length) % lines.length].focus();
        else if (event.key === "Escape" || event.key === "Tab") close();
        else if (event.key === "Enter" || event.key === " ") lines[now]?.click();
        event.preventDefault();
        event.stopPropagation();
      }],
    ];
    for (const [name, does] of ways) document.addEventListener(name, does, true);
    element.addEventListener("click", (event) => event.target.closest("a") && setTimeout(close));
    element.addEventListener("contextmenu", (event) => event.preventDefault());
    open = { close };
    (lines.find((line) => line.ariaChecked === "true") ?? lines[0]).focus({ preventScroll: true });
    return close;
  };
})(typeof window === "undefined" ? globalThis : window);
