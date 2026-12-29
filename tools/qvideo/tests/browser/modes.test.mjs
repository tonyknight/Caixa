// From folders of videos to the page, by the `qvideo` command, and then the whole way in every mode there is: from the folder,
// served and served read-only, by day and by night, from a telephone to a large screen. Nothing goes wrong, nothing is cut off,
// and nothing is asked of anywhere else.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { PYTHON, python, QVIDEO } from "../page/load.mjs";
import { opened, serve, shows } from "./open.mjs";

// The made-up videos, and two vaults of which the first asks nobody about people who do not exist.
const VIDEOS = `
import sys
from pathlib import Path
sys.path.insert(0, "tests")
import video_family
from qvideo.vault import Vault
video_family.build(Path(sys.argv[1]) / "from")
Vault.create(Path(sys.argv[2]) / "Music Videos", "entertainment", look_up=False).close()
`;

let folder, made;
const command = (...words) => {
  const run = spawnSync(PYTHON, ["-m", "qvideo", ...words], { cwd: QVIDEO, encoding: "utf8", env: { ...process.env, PYTHONPATH: join(QVIDEO, "src") } });
  assert.equal(run.stderr, "");
  return run.stdout;
};
before(async () => {
  folder = mkdtempSync(join(tmpdir(), "qvideo-"));
  const root = join(folder, "Vídeo 100% #1");
  python("-c", VIDEOS, folder, root);
  assert.match(command("import", join(folder, "from/music videos"), "--to", join(root, "Music Videos")), /14 videos came in/);
  const said = command("import", join(folder, "from/home videos"), "--to", join(root, "Home Videos"), "--purpose", "home");
  assert.match(said, /19 videos came in/);
  assert.match(said, /3 tags could be a person or something else: .*Lake House/);
  made = await opened(root);
});
after(async () => {
  await made?.close();
  if (folder) rmSync(folder, { recursive: true, force: true });
});
afterEach(() => made?.tidy());

/** What is not all on the screen, or is cut off at a side. */
const cut = () => {
  const inside = (one) => {
    for (let up = one.parentElement; up; up = up.parentElement) if (["hidden", "clip", "auto", "scroll"].includes(getComputedStyle(up).overflowX) && up !== document.documentElement) return up.getBoundingClientRect();
    return { left: 0, right: innerWidth };
  };
  const dotted = (one) => one && (getComputedStyle(one).textOverflow === "ellipsis" || dotted(one.parentElement)); // (a long line ends in …)
  const found = [...document.querySelectorAll("a, button, input, select, p, h1, h2, dt, dd")]
    .filter((one) => one.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && one.getBoundingClientRect().width)
    .filter((one) => !one.closest(".field, .side ul") && !dotted(one)) // (a long query, and on a telephone the views, are moved through)
    .filter((one) => {
      const [own, around] = [one.getBoundingClientRect(), inside(one)];
      return own.right > innerWidth + 1 || own.left < -1 || own.right > around.right + 1 || own.left < around.left - 1;
    })
    .map((one) => `${one.tagName} ${(one.getAttribute("aria-label") ?? one.textContent).slice(0, 40)}`);
  if (document.documentElement.scrollWidth > innerWidth) found.push("the page scrolls sideways");
  if (document.querySelector(".middle").getBoundingClientRect().height < 200) found.push("little is left for the page");
  const screen = document.querySelector(".screen:not([hidden])")?.getBoundingClientRect();
  if (screen && !document.querySelector(".screen.large") && (screen.right > innerWidth + 1 || screen.bottom > innerHeight + 1 || screen.left < 0 || screen.width > innerWidth * 0.8)) found.push(`the small video is at ${JSON.stringify(screen)}`);
  // Buttons that lie on each other cannot be pressed.
  const buttons = [...document.querySelectorAll(".screen:not(.rested) button, .screen:not(.rested) .slider, .actions > *")].filter((one) => one.checkVisibility({ visibilityProperty: true, opacityProperty: true }));
  const boxes = buttons.map((one) => one.getBoundingClientRect());
  for (let a = 0; a < boxes.length; a++) for (let b = a + 1; b < boxes.length; b++) {
    if (buttons[a].closest(".screen, .actions") !== buttons[b].closest(".screen, .actions") || buttons[a].contains(buttons[b])) continue;
    const [one, other] = [boxes[a], boxes[b]];
    if (Math.min(one.right, other.right) - Math.max(one.left, other.left) > 2 && Math.min(one.bottom, other.bottom) - Math.max(one.top, other.top) > 2) found.push(`${buttons[a].title || buttons[a].textContent || "a slider"} lies on ${buttons[b].title || buttons[b].textContent || "a slider"}`);
  }
  return found;
};

/** One visit that uses all there is, and ends with a playlist called `name`. */
async function walk(page, name) {
  const whole = async (where) => assert.deepEqual(await page.evaluate(cut), [], where);
  const side = (text) => page.locator(".side .entry").filter({ has: page.getByText(text, { exact: true }) }).locator("visible=true").first().click();
  const narrow = (await page.evaluate(() => innerWidth)) <= 760;
  const plays = (vault) => page.waitForFunction((vault) => qvideo.page.now.folder === vault && qvideo.page.player.time > 0, vault);
  // All vaults, then the music videos: an artist, and a video, which plays.
  await page.locator(".middle h1").first().waitFor();
  await whole("all vaults");
  await side("Music Videos");
  await shows(page, "Music Videos");
  await whole("the music videos");
  await side("Artists");
  await page.locator(".tile", { hasText: "Marta Quill" }).first().click();
  await shows(page, "Marta Quill");
  await page.waitForFunction(() => [...document.querySelectorAll(".clip img")].some((image) => image.naturalWidth > 0));
  await whole("an artist");
  await page.locator(".clip", { hasText: "Low Tide" }).locator("a").first().click();
  await shows(page, "Low Tide");
  await plays("Music Videos");
  await page.mouse.move(200, 200);
  await whole("a video");
  await page.goBack();
  await shows(page, "Marta Quill");
  await whole("beside a small video");
  const free = await page.evaluate(() => {
    const middle = document.querySelector(".middle");
    middle.scrollTop = middle.scrollHeight;
    const last = Math.max(...[...middle.children].filter((one) => !one.matches(".screen")).map((one) => one.getBoundingClientRect().bottom));
    const small = document.querySelector(".screen.small").getBoundingClientRect().top;
    return [middle.scrollHeight <= middle.clientHeight || last <= small, last, small];
  });
  assert.ok(free[0], `the end of the page lies beneath the small video: ${free}`);
  // A search, by its suggestions and by a field.
  await page.keyboard.press("/");
  await page.keyboard.type("kettle", { delay: 10 });
  await page.locator(".suggestions [role=option]").first().waitFor();
  await whole("suggestions");
  await page.keyboard.press("Enter");
  await shows(page, "Kettle & Flint");
  await side("Videos");
  await page.keyboard.press("/");
  await page.keyboard.type("artist:quill year:1970..2015", { delay: 10 });
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => qvideo.page.state.q && document.querySelector(".middle").innerText.includes("4 videos"));
  await whole("a query");
  // A playlist, from two videos.
  await side("Videos");
  await page.waitForFunction(() => !qvideo.page.state.q && document.querySelectorAll(".clip").length > 1);
  await page.locator(".clip a").nth(0).click({ button: "right" });
  await whole("a menu");
  await page.getByRole("menuitem", { name: "Add to a playlist …" }).click();
  if (await page.getByRole("menuitem", { name: "New playlist …" }).count()) await page.getByRole("menuitem", { name: "New playlist …" }).click();
  await page.getByRole("dialog").getByLabel("Name").fill(name);
  await whole("a window");
  await page.keyboard.press("Enter");
  await page.getByRole("dialog").waitFor({ state: "detached" });
  await page.locator(".clip a").nth(1).click({ button: "right" });
  await page.getByRole("menuitem", { name: "Add to a playlist …" }).click();
  await page.getByRole("menuitem", { name, exact: true }).click();
  await side("Playlists");
  await page.locator(".middle").getByRole("link", { name }).first().click();
  await page.waitForFunction(() => document.querySelectorAll(".lines .entry-line").length === 2);
  await whole("a playlist");
  // The home videos: a year, a person, what needs an answer, a video, and the queue.
  await side("Home Videos");
  await shows(page, "Home Videos");
  await whole("the home videos");
  await side("Years");
  await page.locator(".tile", { hasText: "2004" }).first().click();
  await shows(page, "2004");
  await whole("a year");
  await side("People");
  await page.locator(".tile", { hasText: "Ana Cruz" }).first().click();
  await shows(page, "Ana Cruz");
  await whole("a person");
  // (the first one is older than what browsers play: it is said, and the next one can be played)
  await page.locator(".middle .actions .button.play").first().click();
  await page.locator(".why-not").getByText("This browser cannot play this video").waitFor();
  await whole("what cannot be played");
  await page.keyboard.press("Shift+ArrowRight");
  await plays("Home Videos");
  await side("Home Videos");
  await side("To answer");
  await shows(page, "What needs an answer");
  await page.locator(".middle", { hasText: "Lake House" }).waitFor();
  await whole("what needs an answer");
  await page.keyboard.press("q");
  await page.locator(".entry-line").first().waitFor();
  if (narrow) assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "the queue"); // (it lies over all else there)
  else await whole("beside the queue");
  await page.keyboard.press("q");
  assert.deepEqual(page.complaints, []);
}

const SIZES = { "a small laptop": [1280, 720], "an older one": [1024, 700], "a large screen": [2560, 1300], "a tablet held upright": [768, 1024], "a telephone": [390, 800] };
for (const how of ["from the folder", "served", "served read-only"]) {
  for (const colorScheme of ["light", "dark"]) {
    test(`${how}, ${colorScheme}`, async () => {
      const service = how === "from the folder" ? null : await serve(made.root, ...(how === "served" ? [] : ["--read-only"]));
      try {
        await Promise.all(Object.entries(SIZES).map(async ([size, [width, height]]) => {
          const name = `${size}, ${colorScheme}`;
          // (from the folder there is no need of a network, so there is none)
          const page = await made.open("", { at: service?.address, colorScheme, viewport: { width, height }, offline: !service });
          try {
            await walk(page, name);
            if (how === "served") await page.waitForFunction(() => qvideo.page.stores.every(({ service }) => !service.sending && !service.waits && service.timer === undefined));
          } catch (error) {
            const at = await page.evaluate(() => `${location.hash} “${document.querySelector(".middle")?.innerText.slice(0, 80)}”`).catch(() => "");
            throw new Error(`on ${size}, line ${/modes\.test\.mjs:(\d+)/.exec(error.stack)?.[1]}, at ${at}: ${error.message}`, { cause: error });
          }
          const file = join(made.root, "Music Videos/Playlists", `${name}.json`);
          assert.equal(existsSync(file), how === "served", `${name}: only the service writes into the vault`);
          if (how === "served") {
            assert.equal(JSON.parse(readFileSync(file, "utf-8")).playlist.track.length, 2);
            rmSync(file);
          }
        }));
      } finally {
        await made.tidy();
        await service?.stop();
      }
    });
  }
}

test("without scripts, each page says what the folder is and how it is arranged", async () => {
  const texts = { "": ["Music Videos", "Home Videos"], "Music%20Videos/": ["14 videos", "How the folder is arranged", ".qvideo"], "Home%20Videos/": ["19 videos", "How the folder is arranged", ".qvideo"] };
  const service = await serve(made.root);
  try {
    for (const at of [undefined, service.address]) {
      for (const [place, said] of Object.entries(texts)) {
        const page = await made.open("", { at, javaScriptEnabled: false, colorScheme: "dark" });
        await page.goto(new URL(`${place}index.html`, page.url()).href);
        const text = await page.locator("body").innerText();
        for (const one of said) assert.ok(text.includes(one), `${place || "the library"}: ${one} is not in ${text}`);
        assert.deepEqual(page.complaints, []);
      }
    }
  } finally {
    await service.stop();
  }
});
