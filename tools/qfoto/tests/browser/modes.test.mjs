// From a folder of photos to the gallery, by the `qfoto` command alone, and then in every way there is
// to open it: from the folder, served and served read-only, by day and by night, on a small laptop and
// on a large screen. Nothing may go wrong, nothing be asked of anywhere else, nothing be cut off.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { copyFileSync, mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { PYTHON, QFOTO, python } from "../gallery/load.mjs";
import { opened } from "./open.mjs";

const PHOTOS = `
import sys
from pathlib import Path
sys.path.insert(0, "tests")
import photo_family
photo_family.build(Path(sys.argv[1]))
`;

let folder;
let made;
const command = (...words) => {
  const ran = spawnSync(PYTHON, ["-m", "qfoto", ...words], { cwd: QFOTO, encoding: "utf8" });
  assert.equal(ran.stderr, "");
  return ran.stdout;
};
before(async () => {
  folder = mkdtempSync(join(tmpdir(), "qfoto-"));
  python("-c", PHOTOS, join(folder, "from the camera"));
  const root = join(folder, "Fotografías 100% #1");
  const said = command("import", join(folder, "from the camera"), "--to", root);
  assert.match(said, /Making a new library/);
  assert.match(said, /\d+ files copied/);
  made = await opened(root);
});
after(async () => {
  await made?.close();
  rmSync(folder, { recursive: true, force: true });
});

/** Everything on the screen is inside it: nothing is cut off at the side, and nothing scrolls sideways. */
const cut = () => {
  const inside = (one) => {
    for (let up = one.parentElement; up; up = up.parentElement) if (["hidden", "clip", "auto", "scroll"].includes(getComputedStyle(up).overflowX) && up !== document.documentElement) return up.getBoundingClientRect();
    return { left: 0, right: innerWidth };
  };
  const found = [...document.querySelectorAll("a, button, input, select, p, h1, h2, dt, dd")]
    .filter((one) => one.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && one.getBoundingClientRect().width)
    .filter((one) => !one.closest(".field, .marks, .map")) // (a long query is moved through in its box, and a map has edges)
    .filter((one) => {
      const [own, around] = [one.getBoundingClientRect(), inside(one)];
      return own.right > innerWidth + 1 || own.left < -1 || own.right > around.right + 1 || own.left < around.left - 1;
    })
    .map((one) => `${one.tagName} ${(one.getAttribute("aria-label") ?? one.textContent).slice(0, 40)}`);
  if (document.documentElement.scrollWidth > innerWidth) found.push("the page scrolls sideways");
  return found;
};

/** One visit that uses all there is. */
async function walk(page, { changes }) {
  const rows = () => page.evaluate(() => qfoto.gallery.grid.rows.length);
  const until = (q) => page.waitForFunction((q) => qfoto.gallery.state.q === q, q);
  const whole = async (where) => assert.deepEqual(await page.evaluate(cut), [], where);
  // In a narrow window the panel on the left lies over the photos, and goes once something is chosen.
  const over = (await page.evaluate(() => innerWidth)) <= 900;
  const panel = async () => {
    if (over) await page.getByRole("button", { name: "The panel on the left" }).click();
    await page.locator(".left .entry").first().waitFor();
  };
  const gone = () => (over ? page.locator(".left").waitFor({ state: "hidden" }) : null);
  await panel();
  const all = await rows();
  assert.ok(all > 40);
  await page.waitForFunction(() => [...document.querySelectorAll(".photo img")].filter((one) => one.naturalWidth > 0).length > 5);
  await whole("the gallery");
  // A person, and what is typed.
  await page.getByRole("region", { name: "People", exact: true }).getByRole("link", { name: /^Ana Silva/ }).click();
  await until('person:"Ana Silva"');
  await gone();
  await page.keyboard.press("/");
  await page.keyboard.type("date:2023 ");
  await until('person:"Ana Silva" date:2023');
  assert.ok((await rows()) > 0 && (await rows()) < all);
  await whole("a query");
  await page.keyboard.press("Escape"); // the suggestions
  // A photo, what is known about it, and the next one.
  await page.locator('.photo[tabindex="0"]').dblclick({ position: { x: 40, y: 40 } });
  await page.locator(".detail").waitFor();
  await page.waitForFunction(() => document.querySelector(".detail img")?.naturalWidth > 0);
  if (!(await page.locator(".right").isVisible())) await page.keyboard.press("i");
  await page.locator(".right .is-date").waitFor();
  await whole("a photo");
  if (over) await page.keyboard.press("Escape"); // the panel on the right, which lies over the photo
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("Escape");
  await page.locator(".detail").waitFor({ state: "hidden" });
  // The map, its marks, and back.
  await panel();
  await page.locator(".left .all").click();
  await until("");
  await gone();
  await page.getByRole("button", { name: "Map", exact: true }).click();
  await page.waitForFunction(() => qfoto.gallery.map.marks?.length > 0 || document.querySelectorAll(".map .mark").length > 0);
  await whole("the map");
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => qfoto.gallery.state.view === "photos");
  // Albums are changed where they can be.
  assert.equal(await page.locator('[aria-label="New album or folder"]').count(), changes ? 1 : 0);
  if (changes) {
    await panel();
    await page.getByRole("button", { name: "New album or folder" }).click();
    await page.getByRole("dialog").waitFor();
    await whole("a window");
    await page.keyboard.press("Escape");
  }
  assert.deepEqual(page.complaints, []);
}

const SIZES = { "a small laptop": [1280, 720], "an older one": [1024, 700], "a large screen": [2560, 1300], "a tablet held upright": [768, 1024], "a phone": [390, 800] };
for (const how of ["from the folder", "served", "served read-only"]) {
  for (const colorScheme of ["light", "dark"]) {
    test(`${how}, ${colorScheme}`, async () => {
      const at = how === "from the folder" ? undefined : await made.serve(...(how === "served" ? [] : ["--read-only"]));
      for (const [name, [width, height]] of Object.entries(SIZES)) {
        // From the folder there is no need of a network, so there is none.
        const page = await made.open("", { at, colorScheme, viewport: { width, height }, offline: !at });
        try {
          await walk(page, { changes: how === "served" });
        } catch (error) {
          throw new Error(`on ${name}: ${error.message}`, { cause: error });
        }
        await made.tidy();
      }
    });
  }
}

test("a photo put there by hand is in the gallery after a scan, in every way", async () => {
  const to = join(made.root, "2001/1 - January");
  mkdirSync(to, { recursive: true });
  copyFileSync(join(folder, "from the camera/Scans/print.jpg"), join(to, "By hand.jpg"));
  assert.match(command("scan", made.root), /1 file new/);
  for (const at of [undefined, await made.serve()]) {
    const page = await made.open("#q=hand", { at });
    assert.equal(await page.evaluate(() => qfoto.gallery.store.path(qfoto.gallery.grid.rows[0])), "2001/1 - January/By hand.jpg");
  }
});

test("without scripts, the page says what the folder is, how it is arranged and where the database is", async () => {
  for (const at of [undefined, await made.serve()]) {
    const page = await made.open("", { at, javaScriptEnabled: false });
    const text = await page.locator("body").innerText();
    for (const said of ["photo library", "How the folder is arranged", "Undated", ".qfoto/data/qfoto.db", "cx_photo_overview"]) assert.ok(text.includes(said), said);
  }
});
