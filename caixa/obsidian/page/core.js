// The page of the notes. A page opened from a folder may load neither modules nor data, so every file here is a plain
// script on one name, `reader`, and the data are scripts too, which hand over a text of JSON.
"use strict";
const reader = {};

// --- data ---

{
  const given = new Map(), asked = new Map();

  window.take = (name, text) => given.set(name, text);

  /** What a data file holds: `v1/index`, `v1/0`. It is asked for once. */
  reader.load = (name) => {
    if (!asked.has(name))
      asked.set(name, new Promise((resolve, reject) => {
        const script = document.createElement("script");
        const failed = () => { asked.delete(name); script.remove(); reject(new Error(`${name} could not be read`)); };
        script.src = `.reader/data/${name}.js`;
        script.onerror = failed;
        script.onload = () => {
          if (!given.has(name)) return failed();
          script.remove();
          resolve(JSON.parse(given.get(name)));
          given.delete(name);
        };
        document.head.append(script);
      }));
    return asked.get(name);
  };
}

// --- Caixa, when it is running and hands out this page ---

reader.served = location.protocol.startsWith("http");

/** Ask Caixa for something: `ask("obsidian.versions", {vault, note})`. */
reader.ask = async (method, params) => {
  const asked = { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ method, params }) };
  const said = await fetch("/api/caixa/rpc", asked).then((answer) => answer.json()).catch(() => null);
  if (!said) throw new Error("Caixa does not answer");
  if (!said.ok) throw new Error(said.error.message.replace(/\.$/, ""));
  return said.result;
};

// --- the page's own pieces ---

/** An element: `h("a", {href, class: "to"}, "words", child)`. Whatever is false or null is left out. */
reader.h = (tag, said = {}, ...inside) => {
  const made = document.createElement(tag);
  for (const [name, value] of Object.entries(said)) {
    if (value === null || value === undefined || value === false) continue;
    if (name.startsWith("on")) made.addEventListener(name.slice(2), value);
    else made.setAttribute(name, value === true ? "" : value);
  }
  made.append(...inside.flat().filter((one) => one !== null && one !== undefined && one !== false));
  return made;
};

/** A list of which some are there at once, and the others when one asks for them. */
reader.listed = (name, all, some, item) => {
  const { h } = reader, list = h("ul", { class: name });
  const more = (at) => {
    list.append(...all.slice(at, at + some).map((one) => h("li", {}, item(one))));
    if (at + some >= all.length) return;
    const button = h("button", { class: "more", onclick: () => {
      button.parentElement.remove();
      more(at + some);
      list.children[at + some].firstElementChild.focus();
    } }, `${reader.number(all.length - at - some)} more`);
    list.append(h("li", {}, button));
  };
  more(0);
  return list;
};

reader.number = (value) => value.toLocaleString("en-US");
reader.count = (value, one, several = `${one}s`) => `${reader.number(value)} ${value === 1 ? one : several}`;

const MONTHS = "January February March April May June July August September October November December".split(" ");
/** `21 August 2020`, `August 2020` or `2020`, from as much of `2020-08-21` as is known. */
reader.day = (said) => {
  const [year, month, day] = said.split("-").map(Number);
  return [day || "", month ? MONTHS[month - 1] : "", year || ""].filter(Boolean).join(" ");
};

/** Names as they are compared: without regard to capitals, and to how an accent is encoded. As `links.folded`. */
reader.folded = (text) => text.normalize("NFC").toLowerCase().normalize("NFC");

// --- addresses ---

/** `#vault=My%20Vault&note=Projects/Boat`, from what is said of the place. */
reader.address = (said) => "#" + Object.entries(said)
  .filter(([, value]) => value !== undefined && value !== null && value !== "")
  .map(([name, value]) => `${name}=${encodeURIComponent(value).replaceAll("%2F", "/")}`).join("&");

reader.here = () => {
  const said = {};
  for (const part of location.hash.slice(1).split("&")) {
    const at = part.indexOf("=");
    if (at < 1) continue;
    try { said[part.slice(0, at)] = decodeURIComponent(part.slice(at + 1)); } catch { /* (no address of ours) */ }
  }
  return said;
};
