// From folders of audio to the page, by the `qaudio` command, and then the whole way in every mode there
// is: from the folder, served and served read-only, by day and by night, from a telephone to a large
// screen. Nothing goes wrong, nothing is cut off, and nothing is asked of anywhere else.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { PYTHON, python, QAUDIO } from "../page/load.mjs";
import { opened, serve } from "./open.mjs";

// The made-up audio, and two vaults that ask nobody about people who do not exist.
const AUDIO = `
import sys
from pathlib import Path
sys.path.insert(0, "tests")
import audio_family
from qaudio.vault import Vault
audio_family.build(Path(sys.argv[1]) / "from")
for name, purpose in (("Music", "music"), ("Old Radio", "spoken")):
    Vault.create(Path(sys.argv[2]) / name, purpose, look_up=False).close()
`;

let folder, made;
const command = (...words) => {
  const run = spawnSync(PYTHON, ["-m", "qaudio", ...words], { cwd: QAUDIO, encoding: "utf8", env: { ...process.env, PYTHONPATH: join(QAUDIO, "src") } });
  assert.equal(run.stderr, "");
  return run.stdout;
};
before(async () => {
  folder = mkdtempSync(join(tmpdir(), "qaudio-"));
  const root = join(folder, "Áudio 100% #1");
  python("-c", AUDIO, folder, root);
  assert.match(command("import", join(folder, "from/music"), "--to", join(root, "Music")), /28 songs came in/);
  assert.match(command("import", join(folder, "from/radio"), "--to", join(root, "Old Radio")), /9 episodes came in/);
  made = await opened(root);
});
after(async () => {
  await made?.close();
  if (folder) rmSync(folder, { recursive: true, force: true });
});
afterEach(() => made?.tidy());

/** What is not all on the screen: cut off at a side, or lying under the player. */
const cut = () => {
  const inside = (one) => {
    for (let up = one.parentElement; up; up = up.parentElement) if (["hidden", "clip", "auto", "scroll"].includes(getComputedStyle(up).overflowX) && up !== document.documentElement) return up.getBoundingClientRect();
    return { left: 0, right: innerWidth };
  };
  const dotted = (one) => one && (getComputedStyle(one).textOverflow === "ellipsis" || dotted(one.parentElement)); // (a long line ends in …)
  const found = [...document.querySelectorAll("a, button, input, select, p, h1, h2, dt, dd, [role=columnheader]")]
    .filter((one) => one.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && one.getBoundingClientRect().width)
    .filter((one) => !one.closest(".field, .side ul") && !dotted(one)) // (a long query, and on a telephone the views, are moved through)
    .filter((one) => {
      const [own, around] = [one.getBoundingClientRect(), inside(one)];
      return own.right > innerWidth + 1 || own.left < -1 || own.right > around.right + 1 || own.left < around.left - 1;
    })
    .map((one) => `${one.tagName} ${(one.getAttribute("aria-label") ?? one.textContent).slice(0, 40)}`);
  if (document.documentElement.scrollWidth > innerWidth) found.push("the page scrolls sideways");
  const player = document.querySelector(".player").getBoundingClientRect();
  if (player.bottom > innerHeight + 1 || document.querySelector(".middle").getBoundingClientRect().height < 200) found.push(`the player is at ${player.top} to ${player.bottom}`);
  return found;
};

/** One visit that uses all there is, and ends with a playlist called `name`. */
async function walk(page, name) {
  const whole = async (where) => assert.deepEqual(await page.evaluate(cut), [], where);
  const side = (text) => page.locator(".side .entry").filter({ has: page.getByText(text, { exact: true }) }).locator("visible=true").first().click();
  const about = (title) => page.locator("header.about h1", { hasText: title }).waitFor();
  const narrow = (await page.evaluate(() => innerWidth)) <= 760;
  // All vaults, then the music: an artist, an album, and its songs, which play.
  await page.locator(".middle h1").first().waitFor();
  await whole("all vaults");
  await side("Music");
  await side("Artists");
  await page.locator(".tile", { hasText: "The Paper Lanterns" }).first().click();
  await about("The Paper Lanterns");
  await whole("an artist");
  await page.locator(".tile", { hasText: "Night Ferry" }).first().click();
  await about("Night Ferry");
  await page.waitForFunction(() => [...document.querySelectorAll(".about img")].some((image) => image.naturalWidth > 0));
  await whole("an album");
  await page.locator(".middle").getByRole("button", { name: "Play", exact: true }).first().click();
  await page.waitForFunction(() => qaudio.page.player.time > 0 || qaudio.page.queue.at > 0);
  // A search, by its suggestions and by a field.
  await page.keyboard.press("/");
  await page.keyboard.type("ana reis", { delay: 10 });
  await page.locator(".suggestions [role=option]").first().waitFor();
  await whole("suggestions");
  await page.keyboard.press("Enter");
  await about("Ana Reis");
  await side("Songs");
  await page.keyboard.press("/");
  await page.keyboard.type("artist:lanterns", { delay: 10 });
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => qaudio.page.state.q && document.querySelectorAll(".song[id]").length > 2);
  await whole("a query");
  // Three columns beside each other, where there is room.
  await side("Songs");
  if (!narrow) {
    await page.getByRole("button", { name: "Columns", exact: true }).click();
    await page.getByRole("listbox", { name: "Genres" }).getByRole("option").nth(1).click();
    await page.waitForFunction(() => /^genre:/.test(qaudio.page.state.q));
    await whole("columns");
    await page.getByRole("button", { name: "Columns", exact: true }).click();
    await side("Songs");
  }
  // A playlist, from two songs.
  await page.waitForFunction(() => !qaudio.page.state.q);
  await page.locator(".list").first().focus();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Shift+ArrowDown");
  await page.locator(".song[id] .length").first().click({ button: "right" });
  await whole("a menu");
  await page.getByRole("menuitem", { name: "Add to a playlist …" }).click();
  if (await page.getByRole("menuitem", { name: "New playlist …" }).count()) await page.getByRole("menuitem", { name: "New playlist …" }).click();
  await page.getByRole("dialog").getByLabel("Name").fill(name);
  await whole("a window");
  await page.keyboard.press("Enter");
  await page.getByRole("dialog").waitFor({ state: "detached" });
  await side("Playlists");
  await page.locator(".middle").getByRole("link", { name }).first().click();
  await page.waitForFunction(() => document.querySelectorAll(".song[id]").length === 2);
  await whole("a playlist");
  // The radio: a show, its first episode, and the queue.
  await side("Old Radio");
  await side("Shows");
  await page.locator(".tile", { hasText: "The Harbour Watch" }).first().click();
  await about("The Harbour Watch");
  await whole("a show");
  await page.locator(".middle .actions .button.play").first().click();
  await page.waitForFunction(() => qaudio.page.now.folder === "Old Radio" && (qaudio.page.player.time > 0 || qaudio.page.queue.at > 0));
  await page.keyboard.press("q");
  await page.locator(".entry-line").first().waitFor();
  if (narrow) assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "the queue"); // (it lies over all else there)
  else {
    await side("Music");
    await page.goBack();
    await about("The Harbour Watch");
    await whole("beside the queue");
  }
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
            if (how === "served") await page.waitForFunction(() => qaudio.page.stores.every(({ service }) => !service.sending && !service.waits && service.timer === undefined));
          } catch (error) {
            const at = await page.evaluate(() => `${location.hash} “${document.querySelector(".middle")?.innerText.slice(0, 80)}”`).catch(() => "");
            throw new Error(`on ${size}, line ${/modes\.test\.mjs:(\d+)/.exec(error.stack)?.[1]}, at ${at}: ${error.message}`, { cause: error });
          }
          const file = join(made.root, "Music/Playlists", `${name}.json`);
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
  const texts = { "": ["Music", "Old Radio"], "Music/": ["28 songs", "How the folder is arranged", ".qaudio"], "Old Radio/": ["9 episodes", "How the folder is arranged", ".qaudio"] };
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
