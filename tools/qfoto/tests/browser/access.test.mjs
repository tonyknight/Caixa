// The gallery without a mouse, and for a screen reader, by day and by night: every control has a name,
// all text stands out, and the focus goes everywhere, in order, and is always seen.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { library } from "./open.mjs";

const WIDE = { viewport: { width: 1360, height: 800 } };
let made;
let at;
before(async () => {
  made = await library({ family: true });
  at = await made.serve();
  const page = await made.open("", { at });
  await page.evaluate(async () => {
    const { changes, store } = qfoto.gallery;
    await changes.ask({ do: "make", kind: "folder", name: "Trips" });
    await changes.ask({ do: "make", kind: "album", name: "The best", photos: [store.id[0], store.id[1]] });
    await changes.ask({ do: "make", kind: "smart", name: "Ana", query: 'person:"Ana Silva"' });
  });
  await made.tidy();
});
after(() => made?.close());
afterEach(() => made?.tidy());

const type = async (page, text) => {
  await page.keyboard.press("/");
  await page.keyboard.type(text, { delay: 10 });
};
/** Every view there is: its address, and how to come to it from there. */
const VIEWS = {
  "all photos": [""],
  "a photo chosen": ['#q=person:"Ana Silva"', (page) => page.keyboard.press("ArrowRight")],
  "suggestions": ["", (page) => type(page, "an")],
  "a query that cannot be read": ["", (page) => type(page, "date:x ")],
  "a photo": ["", async (page) => (await page.keyboard.press("ArrowRight"), await page.keyboard.press("Enter"), page.locator(".detail").waitFor())],
  "the map": ["#view=map"],
  "nothing found": ["#q=zzzz"],
  "photos selected": ["#q=album:%22The%20best%22", (page) => page.keyboard.press("Control+a")],
  "saving a smart album": ["#q=beach", (page) => page.getByRole("button", { name: "Save", exact: true }).click()],
  "changing an album": ["", (page) => page.getByRole("button", { name: "Change The best" }).click({ force: true })],
  "adding to an album": ["", async (page) => (await page.keyboard.press("Control+a"), page.locator(".several").getByRole("button", { name: "Add to an album…" }).click())],
};

async function visit(name, options) {
  const [hash, act] = VIEWS[name];
  const page = await made.open(hash, { at, ...WIDE, ...options });
  await page.locator(".left .entry").first().waitFor();
  await act?.(page);
  await page.waitForTimeout(300);
  return page;
}

test("every control has a name", async () => {
  for (const name of Object.keys(VIEWS)) {
    const page = await visit(name);
    const session = await page.context().newCDPSession(page);
    const { nodes } = await session.send("Accessibility.getFullAXTree");
    const nameless = nodes
      .filter((node) => !node.ignored && node.properties?.some((one) => one.name === "focusable" && one.value.value))
      .filter((node) => !node.name?.value.trim() && node.role.value !== "RootWebArea")
      .map((node) => node.role.value);
    assert.deepEqual(nameless, [], name);
    for (const picture of nodes.filter((node) => !node.ignored && node.role?.value === "image")) assert.ok(picture.name?.value, `${name}: a picture with no name`);
    // One main part, headings, and the parts of the page by name.
    if (name === "all photos") {
      const roles = nodes.filter((node) => !node.ignored).map((node) => `${node.role?.value} ${node.name?.value ?? ""}`.trim());
      for (const wanted of ["main", "navigation Narrow down", "complementary About the photo", "banner"]) assert.ok(roles.some((role) => role === wanted), `${wanted} is not there`);
      assert.equal(await page.locator("h1").count(), 1);
    }
  }
});

test("a screen reader meets the photos on the screen, in their order, and no others", async () => {
  const page = await made.open("", { at, viewport: { width: 1000, height: 600 } });
  const read = async () => {
    const { nodes } = await session.send("Accessibility.getFullAXTree");
    return nodes.filter((node) => !node.ignored && node.role?.value === "link" && /^(Photo|Video), /.test(node.name?.value)).map((node) => node.name.value);
  };
  const session = await page.context().newCDPSession(page);
  const there = () => page.evaluate(() => {
    const { grid } = qfoto.gallery;
    return [...grid.drawn.keys()].sort((a, b) => a - b).map((place) => grid.label(grid.rows[place]));
  });
  for (const act of [() => page.mouse.move(600, 300), () => page.mouse.wheel(0, 900), () => page.mouse.wheel(0, -500), () => page.evaluate(() => qfoto.gallery.go({ q: 'person:"Ana Silva"' }))]) {
    await act();
    await page.waitForTimeout(500);
    const now = await there();
    assert.ok(now.length > 5);
    assert.deepEqual(await read(), now);
    // Tab leads to one of them, which is seen.
    const [box, ...more] = await page.locator('.photo[tabindex="0"]').evaluateAll((all) => all.map((one) => one.getBoundingClientRect().toJSON()));
    assert.ok(more.length === 0 && box.top >= 40 && box.bottom <= 600, JSON.stringify([box, more]));
  }
});

/** Every text that stands out too little from what is behind it: `text: contrast`. */
function faint() {
  const numbers = (color) => {
    const [r, g, b, a = 1] = color.match(/[\d.]+/g).map(Number);
    return [r, g, b, a];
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
  const found = [];
  const texts = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (texts.nextNode()) {
    const { parentElement: element, textContent } = texts.currentNode;
    if (!textContent.trim() || !element.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    if (element.closest("script, style, option, :disabled, [inert]")) continue;
    let seen = 1; // how much of it shows through
    for (let one = element; one; one = one.parentElement) seen *= Number(getComputedStyle(one).opacity);
    const back = behind(element);
    const color = numbers(getComputedStyle(element).color);
    const [a, b] = [light(over([...color.slice(0, 3), color[3] * seen], back)), light(back)].sort((x, y) => y - x);
    const contrast = (a + 0.05) / (b + 0.05);
    if (contrast < 4.5) found.push(`${textContent.trim().slice(0, 30)}: ${contrast.toFixed(2)}`);
  }
  return [...new Set(found)];
}

for (const colorScheme of ["light", "dark"]) {
  test(`all text stands out, ${colorScheme}`, async () => {
    for (const name of Object.keys(VIEWS)) {
      const page = await visit(name, { colorScheme });
      assert.deepEqual(await page.evaluate(faint), [], name);
    }
  });
}

/** What has the focus, whether it is seen, and how. */
function focus() {
  const one = document.activeElement;
  if (!one || one === document.body) return null;
  one.dataset.seen = Number(one.dataset.seen ?? 0) + 1;
  const style = getComputedStyle(one);
  const near = one.closest(".field");
  const shows = [style, near && getComputedStyle(near), getComputedStyle(one.closest(".photo") ?? one, "::after")].some(
    (said) => said && ((said.outlineStyle !== "none" && parseFloat(said.outlineWidth) >= 2) || said.boxShadow !== "none"),
  );
  const box = one.getBoundingClientRect();
  const inside = box.width > 0 && box.right > 0 && box.bottom > 0 && box.left < innerWidth && box.top < innerHeight;
  return { what: (one.getAttribute("aria-label") ?? one.textContent).trim().slice(0, 40) || one.tagName, shows, inside, opacity: Number(style.opacity) };
}

test("Tab goes through all of it, and the focus is always seen", async () => {
  for (const name of ["all photos", "a photo chosen", "a photo", "the map", "photos selected", "saving a smart album", "changing an album", "adding to an album"]) {
    const page = await visit(name, { reducedMotion: "reduce" });
    await page.evaluate(() => {
      // From the top of the page; a window that is open has the focus already, and keeps it.
      if (document.querySelector("dialog[open]")) return (document.activeElement.dataset.seen = 1);
      document.body.tabIndex = -1;
      document.body.focus();
      document.body.removeAttribute("tabindex");
    });
    const seen = [];
    for (let k = 0; k < 160; k++) {
      await page.keyboard.press("Tab");
      const now = await page.evaluate(focus);
      if (!now) break; // out of the page, into the browser's own
      if (await page.evaluate(() => Number(document.activeElement.dataset.seen) > 1)) break; // round again
      assert.ok(now.shows, `${name}: the focus is not seen on ${now.what}`);
      assert.ok(now.inside && now.opacity > 0.5, `${name}: ${now.what} is not on the screen`);
      seen.push(now.what);
    }
    const left = await page.evaluate(() =>
      [...document.querySelectorAll("a[href], button, input, select, textarea, summary, [tabindex='0']")]
        .filter((one) => one.checkVisibility({ visibilityProperty: true }) && !one.disabled && one.tabIndex >= 0 && !one.closest("[inert]") && (!document.querySelector("dialog[open]") || one.closest("dialog")))
        .filter((one) => !one.dataset.seen && !(one.type === "radio" && !one.checked))
        .map((one) => (one.getAttribute("aria-label") ?? one.textContent).trim() || one.outerHTML.slice(0, 80)),
    );
    assert.deepEqual(left, [], `${name}: Tab does not reach these`);
    assert.ok(seen.length >= 2, `${name}: ${seen}`);
  }
});

test("a whole visit with the keys alone", async () => {
  const page = await made.open("", { at, ...WIDE });
  const press = async (...keys) => {
    for (const key of keys) await page.keyboard.press(key);
  };
  const state = (what, wanted) => page.waitForFunction(([what, wanted]) => qfoto.gallery.state[what] === wanted, [what, wanted]);
  // To the panel: the first smart album, then what is in it.
  await press("Tab");
  for (let k = 0; k < 60 && !/^Ana/.test(await page.evaluate(() => document.activeElement.textContent)); k++) await press("Tab");
  await press("Enter");
  await state("q", 'person:"Ana Silva"');
  // On to the photos: choose, open, look, and back to the same place.
  for (let k = 0; k < 150 && !(await page.evaluate(() => Boolean(document.activeElement.closest(".middle")))); k++) await press("Tab");
  await press("ArrowRight", "ArrowRight");
  const chosen = await page.evaluate(() => qfoto.gallery.grid.chosen);
  await press("Enter");
  await page.locator(".detail").waitFor();
  await press("ArrowRight", "Escape");
  await page.locator(".detail").waitFor({ state: "hidden" });
  const now = await page.evaluate(() => [qfoto.gallery.grid.chosen, document.activeElement.className]);
  assert.equal(now[0], chosen + 1);
  assert.match(now[1], /photo/);
  // A search, taken back part by part; then the map, closer, and back.
  await press("/");
  await page.keyboard.type("date:2018 ");
  await state("q", 'person:"Ana Silva" date:2018');
  await press("Backspace", "Escape");
  for (let k = 0; k < 20 && (await page.evaluate(() => document.activeElement.textContent)) !== "Map"; k++) await press("Tab");
  await press("Enter");
  await state("view", "map");
  await press("+", "ArrowLeft", "Escape");
  await state("view", "photos");
  assert.deepEqual(page.complaints, []);
});
