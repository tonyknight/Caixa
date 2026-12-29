// The page without a mouse, and for a screen reader, by day and by night: every control has a name, all
// text stands out, and the focus goes everywhere and is always seen.
import assert from "node:assert/strict";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { library, serve } from "./open.mjs";

// A text, facts and notes for the first artist, and one of whom the sources know several; in both vaults a playlist, with a video
// that is not here, and a way back.
const WRITE = `
import json, sys
from pathlib import Path
from qvideo import answers, describe, follow, index, playlists, tags
from qvideo.lookup import found
from qvideo.lookup.wanted import wanted
from qvideo.vault import Vault
with Vault.open(Path(sys.argv[1])) as vault:
    ask = vault.database.execute
    if vault.purpose.centre == "artist":
        some = [one for one, in ask("SELECT name FROM cx_name WHERE name_id IN (SELECT name_id FROM cx_credit WHERE role = 'artist') ORDER BY sort_name")]
        said = answers.read(vault.folder / answers.FILE)
        said.say_pages(some[0], ["https://lanterns.example/", "../../index.html"])
        answers.write(vault.folder / answers.FILE, said)
        place = vault.folder / "about"
        place.mkdir(exist_ok=True)
        head = f"---\\nartist: {some[0]}\\nfrom: Porto\\nfounded: 1974-05-01\\nwebsite: https://lanterns.example/\\ntext_from: https://en.wikipedia.org/wiki/L\\ntext_licence: CC BY-SA 4.0\\n---\\n"
        (place / "one.md").write_text(head + "They were a [band](https://a.example/). " * 60 + "\\n\\n## Later\\n\\nThen not.\\n\\n## Notes\\n\\nSeen in *Porto*.\\n", "utf-8")
        assert not describe.written(vault).failed
        for one in list(wanted(vault))[1:4]:
            two = [{"id": f"0000000{k}-0000-4000-8000-000000000000", "name": one.name, "albums": ["Rope"], "about": "a painter"} for k in (1, 2)]
            found.write(vault, one, {"state": "check", "candidates": two}, {})
    tags.write_people(vault.folder / tags.PEOPLE, [], tags.Back("The whole library", "../../index.html"))
    lists = vault.root / "Playlists"
    lists.mkdir(exist_ok=True)
    paths = [path for path, in ask("SELECT file_path FROM cx_video ORDER BY video_id LIMIT 6")]
    (lists / "The best.json").write_text(json.dumps({"playlist": {"title": "The best", "annotation": "For the car.", "track": [*({"location": [path]} for path in paths), {"title": "Not here", "creator": "Somebody"}]}}))
    follow.follow(vault)
    playlists.keep(vault)
    index.write(vault)
`;

const WIDE = { viewport: { width: 1360, height: 800 } };
let made, served;
before(async () => {
  made = await library({ videos: 400, long: 40 });
  for (const vault of ["Music Videos", "Home Videos"]) python("-c", WRITE, join(made.root, vault));
  served = await serve(made.root);
});
after(async () => {
  await served?.stop();
  await made?.close();
});
afterEach(() => made?.tidy());

const all = (page) => page.evaluate(() => {
  const { page: it } = qvideo;
  it.setVolume(0);
  it.play(it.store, it.store.order.filter((row) => it.store.length[row] > 20));
});
const clip = (page) => page.locator(".clip a").first();
const tile = async (page) => (await page.locator(".middle .tile").first().click(), page.locator("header.about").waitFor());
const type = async (page, text) => {
  await page.keyboard.press("/");
  await page.keyboard.type(text, { delay: 10 });
};
const menu = (page) => page.locator(".clip a").nth(2).click({ button: "right" });
const MUSIC = "#vault=Music+Videos";
const HOME = "#vault=Home+Videos";
/** Every view there is: its address, and how to come to it from there. */
const VIEWS = {
  "all vaults": [""],
  "music videos": [MUSIC],
  "artists": [`${MUSIC}&view=artists`],
  "videos": [`${MUSIC}&view=videos`],
  "a video, and the queue": [`${MUSIC}&view=videos`, async (page) => {
    await clip(page).click();
    await page.waitForFunction(() => qvideo.page.state.video);
    await page.evaluate(() => qvideo.page.player.film.pause()); // (else the buttons go after a while)
    await page.keyboard.press("q");
    await page.locator(".entry-line").first().waitFor();
  }],
  "a small video beside a list": [`${MUSIC}&view=artists`, async (page) => (await all(page), await page.evaluate(() => qvideo.page.player.film.pause()), await page.goBack(), page.locator(".screen.small").waitFor())],
  "a menu": [`${MUSIC}&view=videos`, menu],
  "genres": [`${MUSIC}&view=genres`],
  "decades": [`${MUSIC}&view=decades`],
  "years of music": [`${MUSIC}&view=years`],
  "playlists": [`${MUSIC}&view=playlists`],
  "a playlist": [`${MUSIC}&playlist=The+best`],
  "an artist": [`${MUSIC}&view=artists`, tile],
  "suggestions": [MUSIC, (page) => type(page, "a")],
  "a query": [`${MUSIC}&q=year:1990..2005+-genre:folk`],
  "a query that cannot be read": [MUSIC, async (page) => (await type(page, "year:x"), await page.keyboard.press("Enter"), page.locator(".search .wrong").waitFor())],
  "nothing found": [`${MUSIC}&q=zzzz`],
  "everything about a video": [`${MUSIC}&view=videos`, async (page) => {
    await menu(page);
    await page.getByRole("menuitem", { name: /^About this/ }).click();
    await page.getByRole("dialog").waitFor();
  }],
  "a new playlist": [`${MUSIC}&view=playlists`, async (page) => (await page.getByRole("button", { name: /^New playlist/ }).click(), page.getByRole("dialog").waitFor())],
  "home videos": [HOME],
  "years": [`${HOME}&view=years`],
  "a year": [`${HOME}&view=years`, async (page) => (await page.locator(".middle .tile").first().click(), page.locator(".grid h2").first().waitFor())],
  "people": [`${HOME}&view=people`],
  "a person": [`${HOME}&view=people`, tile],
  "subjects": [`${HOME}&view=subjects`],
  "what needs an answer": [`${HOME}&view=questions`],
  "without a date": [`${HOME}&view=undated`],
};

async function visit(name, options) {
  const [hash, act] = VIEWS[name];
  const page = await made.open(hash, { at: served.address, ...WIDE, ...options });
  await page.waitForFunction(() => qvideo.page.stores.every((store) => store.whole || (qvideo.page.store && store !== qvideo.page.store)));
  await page.locator(".middle h1").first().waitFor();
  await act?.(page);
  await page.waitForTimeout(250);
  return page;
}
/** Every view once, several at a time. What `look` finds, by the view's name. */
async function each(names, look, options) {
  const found = {};
  const waiting = [...names];
  await Promise.all([0, 1, 2].map(async () => {
    for (let name; (name = waiting.shift()); ) {
      const page = await visit(name, options).catch((error) => assert.fail(`${name}: ${error.message}`));
      const said = await look(page, name);
      if (said?.length) found[name] = said;
      await page.context().close();
    }
  }));
  return found;
}

test("every control has a name", async () => {
  const found = await each(Object.keys(VIEWS), async (page, name) => {
    const session = await page.context().newCDPSession(page);
    const nodes = (await session.send("Accessibility.getFullAXTree")).nodes.filter((node) => !node.ignored);
    const wrong = nodes
      .filter((node) => node.properties?.some((one) => one.name === "focusable" && one.value.value) || ["image", "button", "link"].includes(node.role?.value))
      .filter((node) => !node.name?.value.trim() && !(node.role.value === "RootWebArea" || node.role.value === "main"))
      .map((node) => `${node.role.value} without a name`);
    if (await page.locator("h1").count() !== 1) wrong.push("not one h1");
    if (name === "music videos") {
      const roles = nodes.map((node) => `${node.role?.value} ${node.name?.value ?? ""}`.trim());
      for (const part of ["main", "navigation The vaults", "banner", "search"]) if (!roles.includes(part)) wrong.push(`${part} is not there`);
    }
    if (name === "a video, and the queue" && !nodes.some((node) => node.role?.value === "region" && node.name?.value === "Player")) wrong.push("the player is not there");
    return [...wrong, ...page.complaints];
  });
  assert.deepEqual(found, {});
});

/** Every text that stands out too little from what is behind it: `text: contrast`. `chosen`: what is left out. */
function faint(chosen) {
  const canvas = new OffscreenCanvas(1, 1).getContext("2d", { willReadFrequently: true });
  const numbers = (color) => {
    canvas.clearRect(0, 0, 1, 1);
    canvas.fillStyle = color; // (also `color(srgb …)`, which a mixture is)
    canvas.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = canvas.getImageData(0, 0, 1, 1).data;
    return [r, g, b, a / 255];
  };
  const over = ([r, g, b, a], [R, G, B]) => [r * a + R * (1 - a), g * a + G * (1 - a), b * a + B * (1 - a), 1];
  const light = ([r, g, b]) => {
    const [x, y, z] = [r, g, b].map((v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
    return 0.2126 * x + 0.7152 * y + 0.0722 * z;
  };
  const behind = (element) => {
    if (!element) return [255, 255, 255, 1];
    const own = numbers(getComputedStyle(element).backgroundColor);
    return own[3] === 1 ? own : over(own, behind(element.parentElement));
  };
  const apart = (one, other) => {
    const [a, b] = [light(one), light(other)].sort((x, y) => y - x);
    return (a + 0.05) / (b + 0.05);
  };
  const through = (element) => {
    let seen = 1; // how much of it shows
    for (let one = element; one; one = one.parentElement) seen *= Number(getComputedStyle(one).opacity);
    return seen;
  };
  const found = [];
  const check = (element, color, least, what) => {
    const back = behind(element);
    const [r, g, b, a] = numbers(color);
    const contrast = apart(over([r, g, b, a * through(element)], back), back);
    if (contrast < least) found.push(`${what}: ${contrast.toFixed(2)}`);
  };
  const seen = (element) => element.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && !element.closest("script, style, option, :disabled, [inert]") && !(chosen && element.matches(chosen));
  const texts = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (texts.nextNode()) {
    const { parentElement: element, textContent } = texts.currentNode;
    if (textContent.trim() && seen(element)) check(element, getComputedStyle(element).color, /^[★☆½✓]+$/.test(textContent.trim()) ? 3 : 4.5, `${element.className || element.tagName} “${textContent.trim().slice(0, 30)}”`);
  }
  for (const input of document.querySelectorAll("input[placeholder]")) if (seen(input) && !input.value && input.placeholder) check(input, getComputedStyle(input, "::placeholder").color, 4.5, `placeholder ${input.placeholder}`);
  // What a button without words shows.
  for (const icon of document.querySelectorAll("button .icon, a .icon")) if (seen(icon)) check(icon, getComputedStyle(icon).color, 3, `the picture of ${icon.closest("button, a").ariaLabel}`);
  // The colours of pictures that are letters go by the name: each of them is tried on one that is there.
  const [picture] = document.querySelectorAll(".letters");
  if (picture) for (let k = 0; k < 8; k++) {
    picture.className = picture.className.replace(/tone\d/, `tone${k}`);
    check(picture, getComputedStyle(picture).color, 4.5, `tone${k}`);
  }
  return [...new Set(found)];
}

// By day, the numbers on the left are fainter than all else: their orange is the maintainer's choice (2026-12-28).
const CHOSEN = { light: ".side .entry:not([aria-current]) .many", dark: "" };
for (const colorScheme of ["light", "dark"]) {
  test(`all text stands out, ${colorScheme}`, async () => {
    assert.deepEqual(await each(Object.keys(VIEWS), (page) => page.evaluate(faint, CHOSEN[colorScheme]), { colorScheme }), {});
  });
}

/** What has the focus, whether that is seen, and whether it is on the screen. */
function focus() {
  const one = document.activeElement;
  if (!one || one === document.body) return null;
  one.dataset.seen = Number(one.dataset.seen ?? 0) + 1;
  const drawn = (said) => said && ((said.outlineStyle !== "none" && parseFloat(said.outlineWidth) >= 2) || said.boxShadow !== "none");
  const field = one.closest(".field");
  const at = one.matches(".lines, .options, .entries") && one.querySelector(".at");
  const shows = drawn(getComputedStyle(one)) || (field && drawn(getComputedStyle(field))) || (at && drawn(getComputedStyle(at)));
  const box = one.getBoundingClientRect();
  return {
    what: (one.getAttribute("aria-label") ?? one.textContent).trim().slice(0, 40) || one.outerHTML.slice(0, 60),
    shows: Boolean(shows), again: one.dataset.seen > 1,
    inside: box.width > 0 && box.right > 0 && box.bottom > 0 && box.left < innerWidth && box.top < innerHeight,
    opacity: Number(getComputedStyle(one).opacity),
  };
}

test("Tab goes through all of it, and the focus is always seen", async () => {
  const names = Object.keys(VIEWS).filter((name) => !["a menu", "suggestions", "a query that cannot be read"].includes(name));
  const found = await each(names, async (page) => {
    await page.evaluate(() => {
      // From the top of the page; a window that is open has the focus already, and keeps it.
      if (document.querySelector("dialog[open]")) return (document.activeElement.dataset.seen = 1);
      document.body.tabIndex = -1;
      document.body.focus();
      document.body.removeAttribute("tabindex");
    });
    const wrong = [];
    for (let k = 0; k < 250; k++) {
      await page.keyboard.press("Tab");
      const now = await page.evaluate(focus);
      if (!now || now.again) break; // out of the page into the browser's own, or round again
      if (!now.shows) wrong.push(`the focus is not seen on ${now.what}`);
      if (!now.inside || now.opacity <= 0.5) wrong.push(`${now.what} is not on the screen`);
    }
    const left = await page.evaluate(() =>
      [...document.querySelectorAll("a[href], button, input, select, textarea, summary, [tabindex='0']")]
        .filter((one) => one.checkVisibility({ visibilityProperty: true }) && !one.disabled && one.tabIndex >= 0 && (!document.querySelector("dialog[open]") || one.closest("dialog")))
        .filter((one) => !one.dataset.seen && !one.closest(".rows")) // (of what is drawn as one scrolls, some is gone again)
        .map((one) => `Tab does not reach ${(one.getAttribute("aria-label") ?? one.textContent).trim() || one.outerHTML.slice(0, 80)}`));
    return [...wrong, ...left];
  }, { reducedMotion: "reduce" });
  assert.deepEqual(found, {});
});

test("a whole visit with the keys alone", async () => {
  const page = await made.open("", { at: served.address, ...WIDE });
  await page.waitForFunction(() => qvideo.page.stores.every((store) => store.whole));
  await page.evaluate(() => qvideo.page.setVolume(0));
  const press = async (...keys) => {
    for (const key of keys) await page.keyboard.press(key);
  };
  const words = () => page.evaluate(() => (document.activeElement.getAttribute("aria-label") ?? document.activeElement.textContent).trim());
  /** Tab until one is there. */
  const to = async (wanted, most = 80) => {
    for (let k = 0; k < most; k++) {
      await press("Tab");
      if (wanted.test(await words())) return;
    }
    assert.fail(`Tab does not come to ${wanted}`);
  };
  const on = (selector) => page.evaluate((selector) => document.activeElement.matches(selector), selector);
  // From the left side to the music videos, their artists, and one of them.
  await to(/^Music Videos$/);
  await press("Enter");
  await to(/^Artists/);
  await press("Enter");
  await page.waitForFunction(() => qvideo.page.state.view === "artists");
  await page.locator(".tile").first().waitFor();
  const [name] = (await page.locator(".tile .name, .tile a").first().textContent()).split("\n");
  await to(new RegExp(name.trim().replace(/[^\w ]/g, ".")), 150);
  await press("Enter");
  await page.locator("header.about").waitFor();
  // A search, and of what it finds two are chosen and played.
  await press("/");
  await page.keyboard.type("year:1960..");
  await press("Enter");
  await page.waitForFunction(() => qvideo.page.state.q === "year:1960..");
  await page.locator(".clip").first().waitFor();
  await page.evaluate(() => document.activeElement.blur());
  for (let k = 0; k < 150 && !(await on(".clip, .clip *")); k++) await press("Tab");
  await press("ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp", "ArrowRight", "Enter");
  await page.waitForFunction(() => qvideo.page.state.video && qvideo.page.player.playing);
  assert.equal(await page.evaluate(() => qvideo.page.queue.at), 1);
  await press(" ");
  await page.waitForFunction(() => !qvideo.page.player.playing);
  await press("Escape");
  await page.waitForFunction(() => !qvideo.page.state.video);
  // Into a playlist, by the menu.
  await page.evaluate(() => document.activeElement.blur());
  for (let k = 0; k < 150 && !(await on(".clip, .clip *")); k++) await press("Tab");
  await press("Shift+F10");
  await page.locator(".menu").waitFor();
  for (let k = 0; k < 20 && !/playlist/i.test(await words()); k++) await press("ArrowDown");
  await press("Enter");
  await page.locator(".menu, dialog").first().waitFor();
  for (let k = 0; k < 20 && !(await page.getByRole("dialog").count()) && !/^New playlist/.test(await words()); k++) await press("ArrowDown");
  if (!(await page.getByRole("dialog").count())) await press("Enter");
  await page.getByRole("dialog").waitFor();
  await press("Control+a");
  await page.keyboard.type("By keys");
  await press("Enter");
  await page.getByRole("dialog").waitFor({ state: "detached" });
  await page.waitForFunction(() => qvideo.page.store.lists.all.some(({ title }) => title === "By keys"));
  // The queue: moved, one removed, and hidden again.
  const size = await page.evaluate(() => qvideo.page.queue.size);
  await page.evaluate(() => document.activeElement.blur());
  await press("q");
  await to(/^Queue$/, 200);
  await press("End", "Alt+ArrowUp", "Delete");
  await page.waitForFunction((size) => qvideo.page.queue.size === size - 1, size);
  await press("Escape");
  // In the home videos, what a tag is.
  await to(/^Home Videos$/, 200);
  await press("Enter");
  await to(/^To answer/, 200);
  await press("Enter");
  await page.waitForFunction(() => qvideo.page.state.view === "questions");
  const waiting = await page.evaluate(() => qvideo.questions(qvideo.page.store).tags.length);
  await to(/ is a person$/, 200);
  await press("Enter");
  await page.waitForFunction((waiting) => qvideo.questions(qvideo.page.store).tags.length < waiting, waiting);
  assert.deepEqual(page.complaints, []);
});
