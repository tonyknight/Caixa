// A vault in a real browser, opened from its folder. Used by every test here.
import { mkdtempSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { pathToFileURL } from "node:url";
import { python } from "../page/load.mjs";

const require = createRequire(import.meta.url);

function playwright() {
  for (const from of ["playwright", "playwright-core", "@playwright/test"]) {
    try {
      return require(from);
    } catch {}
  }
  throw new Error("Playwright is needed: npm install -g playwright, and set NODE_PATH to `npm root -g`");
}

export const browserOf = () => playwright().chromium.launch();

const MAKE = `
import sys
from pathlib import Path
sys.path.insert(0, "tests")
import large_vault
from qaudio import index
from qaudio.vault import Vault
make = getattr(large_vault, sys.argv[2])
with Vault.open(make(Path(sys.argv[1]), *map(int, sys.argv[3:]))) as vault:
    index.write(vault)
    print(vault.root)
`;

/** A made-up vault in a folder of its own, removed by `close`: songs that are tones of four seconds, or three
 * of ten of them `long` ones; with `shows`, so many of them, each with episodes that are all `long`. */
export async function vault({ recordings = 2000, artists = 120, long = 4, shows = 0 } = {}) {
  const folder = mkdtempSync(join(tmpdir(), "qaudio #1 "));
  const root = python("-c", MAKE, folder, shows ? "build_shows" : "build", String(recordings), String(shows || artists), String(long)).trim();
  const visits = await opened(root);
  return {
    ...visits,
    async close() {
      await visits.close();
      rmSync(folder, { recursive: true, force: true });
    },
  };
}

/** Two made-up vaults beside each other, `Music` and `Radio`: the library is the folder around them. */
export async function library({ recordings = 600, artists = 40, episodes = 120, shows = 4, long = 30 } = {}) {
  const folder = mkdtempSync(join(tmpdir(), "qaudio #2 "));
  python("-c", MAKE, folder, "build", String(recordings), String(artists), String(long));
  const root = dirname(python("-c", MAKE, folder, "build_shows", String(episodes), String(shows), String(long)).trim());
  const visits = await opened(root);
  return {
    ...visits,
    async close() {
      await visits.close();
      rmSync(folder, { recursive: true, force: true });
    },
  };
}

/** Ways to visit a vault that is there, or a library. */
export async function opened(root) {
  const browser = await browserOf();
  return {
    root,
    address: pathToFileURL(join(root, "index.html")).href,
    browser,
    /** Close the pages a test opened: many at once are more than a small computer can hold. */
    tidy: () => Promise.all(browser.contexts().map((context) => context.close())),
    close: () => browser.close(),
    /** Open the page. It must never complain, nor ask for anything from elsewhere. */
    async open(hash = "", { at, ...options } = {}) {
      const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, ...options });
      const page = await context.newPage();
      page.setDefaultTimeout(10000);
      page.complaints = [];
      page.on("pageerror", (error) => page.complaints.push(String(error)));
      page.on("console", (message) => message.type() === "error" && page.complaints.push(message.text()));
      page.on("request", (request) => {
        if (!request.url().startsWith(at || pathToFileURL(root).href)) page.complaints.push(`asked for ${request.url()}`);
      });
      await page.goto((at || this.address) + hash);
      if (options.javaScriptEnabled !== false) await page.waitForFunction(() => (window.qaudio?.page?.store ?? window.qaudio?.page?.now)?.whole);
      return page;
    },
  };
}
