// Formulas and diagrams: KaTeX and Mermaid draw them, each loaded for the first note that has some. What they cannot read stays as
// its text. Nothing in either can lead anywhere: KaTeX is told not to trust a note, and Mermaid's drawing is cleaned here again.
"use strict";

{
  const { h } = reader;
  const APP = ".reader/app/";
  const SLOW = 1500; // milliseconds that a note waits for its diagrams, before it is shown without them
  const loaded = new Map();

  /** Load a script, once. */
  const script = (name) => {
    if (!loaded.has(name))
      loaded.set(name, new Promise((resolve, reject) => {
        const failed = () => { loaded.delete(name); one.remove(); reject(new Error(`${name} could not be read`)); };
        const one = h("script", { src: APP + name, onload: resolve, onerror: failed });
        document.head.append(one);
      }));
    return loaded.get(name);
  };

  // --- formulas ---

  const formulas = async (content) => {
    const all = [...content.querySelectorAll(".math")];
    if (!all.length) return;
    if (!document.querySelector("link[href*='katex']")) document.head.append(h("link", { rel: "stylesheet", href: `${APP}katex/katex.min.css` }));
    await script("katex/katex.min.js");
    for (const one of all) {
      const said = one.textContent, made = h("span", {});
      try {
        window.katex.render(said, made, {
          displayMode: one.tagName === "DIV" || one.classList.contains("display"), trust: false, strict: "ignore", maxSize: 40, maxExpand: 1000,
        });
      } catch { continue; }
      one.classList.add("drawn");
      one.replaceChildren(made.firstElementChild);
    }
  };

  // --- diagrams ---

  const night = matchMedia("(prefers-color-scheme: dark)");
  const colour = (name) => getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim();

  const setUp = () => window.mermaid.initialize({
    startOnLoad: false, securityLevel: "strict", suppressErrorRendering: true, theme: "base", maxTextSize: 100_000, maxEdges: 1000,
    fontFamily: getComputedStyle(document.body).fontFamily,
    secure: ["secure", "securityLevel", "startOnLoad", "maxTextSize", "maxEdges", "suppressErrorRendering", "themeCSS", "fontFamily", "altFontFamily"],
    themeVariables: {
      darkMode: night.matches, background: colour("page"), primaryColor: colour("card"), primaryTextColor: colour("text"), primaryBorderColor: colour("accent"),
      secondaryColor: colour("blank"), tertiaryColor: colour("panel"), lineColor: colour("quiet"), textColor: colour("text"), noteBkgColor: colour("blank"),
      noteTextColor: colour("text"), noteBorderColor: colour("quiet"), edgeLabelBackground: colour("page"), fontSize: "15px",
    },
  });

  const NOT = "script, iframe, object, embed, link, meta, base, form, input, button, image, img, video, audio, animate, set, animateMotion, animateTransform";
  const inside = (value) => /^\s*#/.test(value);

  /** Mermaid's drawing, with nothing in it that runs, loads or leads anywhere. */
  const cleaned = (svg) => {
    const held = h("template", {});
    held.innerHTML = svg;
    held.content.querySelectorAll(NOT).forEach((one) => one.remove());
    for (const style of held.content.querySelectorAll("style")) style.textContent = safe(style.textContent);
    for (const one of held.content.querySelectorAll("*"))
      for (const { name, value } of [...one.attributes]) {
        const plain = name.toLowerCase();
        if (plain.startsWith("on") || ["src", "srcset", "srcdoc", "action", "formaction", "tabindex"].includes(plain)) one.removeAttribute(name);
        else if (/(^|:)href$/.test(plain) && !(one.localName !== "a" && inside(value))) one.removeAttribute(name);
        else if (value.includes("url(") || plain === "style") one.setAttribute(name, safe(value));
      }
    return held.content.querySelector("svg");
  };

  /** Without what a style could load. */
  const safe = (style) => style.replace(/@import[^;]*;?/gi, "").replace(/url\(\s*(?!\s*["']?#)[^)]*\)?/gi, "none");

  let queue = Promise.resolve(), number = 0;

  /** Draw a diagram in the place of its text. Mermaid can do one at a time. */
  const diagram = (one) => {
    queue = queue.then(async () => {
      const said = one.textContent;
      try {
        const { svg } = await window.mermaid.render(`diagram-${++number}`, said);
        const made = cleaned(svg);
        if (made) one.replaceWith(h("figure", { class: "diagram", "data-place": one.dataset.place }, made));
      } catch { /* (it stays as its text) */ } finally {
        document.querySelectorAll(`#diagram-${number}, #ddiagram-${number}`).forEach((left) => left.closest(".middle") || left.remove());
      }
    });
    return queue;
  };

  const diagrams = async (content) => {
    const all = [...content.querySelectorAll('pre[data-lang="mermaid"]')];
    if (!all.length) return;
    await script("mermaid/mermaid.min.js");
    setUp();
    await Promise.all(all.map(diagram));
  };

  /** Draw what is in a note. It waits for formulas, which are quick, and for a while for diagrams. */
  reader.figures = async (content) => {
    const late = diagrams(content).catch(() => {});
    await formulas(content).catch(() => {});
    await Promise.race([late, new Promise((resolve) => setTimeout(resolve, SLOW))]);
  };

  // By day and by night the colours of a diagram are others, and they are in the drawing itself.
  night.addEventListener("change", () => document.querySelector(".diagram") && reader.again());
}
