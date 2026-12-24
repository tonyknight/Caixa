// A library in a real browser, opened from its folder. Used by every test here.
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { PYTHON, QFOTO, python } from "../gallery/load.mjs";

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

/** Visit a library's gallery from its folder, on a computer `slow` times slower than this one. */
export async function visit(browser, root, { slow = 1, before, hash = "", ...options } = {}) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, ...options });
  const page = await context.newPage();
  page.setDefaultTimeout(20000);
  if (before) await page.addInitScript(before);
  if (slow > 1) await (await context.newCDPSession(page)).send("Emulation.setCPUThrottlingRate", { rate: slow });
  await page.goto(pathToFileURL(join(root, "index.html")).href + hash, { waitUntil: "commit" });
  return page;
}

const IMPORT = `
import sys
from pathlib import Path
sys.path.insert(0, "tests")
import photo_family
from qfoto import intake
from qfoto.library import Library
folder, root = map(Path, sys.argv[1:])
photo_family.build(folder)
with Library.create(root, time_zone="Europe/Lisbon") as library:
    intake.take_in(library, folder)
`;

/** A made-up library in a folder of its own, removed by `close`: thousands of photos that are only
 * rows and thumbnails, or, with `family`, the small photo family taken in as anyone's photos are. */
export async function library({ photos = 3000, pictures = 3, family = false } = {}) {
  const folder = mkdtempSync(join(tmpdir(), "qfoto-"));
  const root = join(folder, "Our photos #1");
  if (family) python("-c", IMPORT, join(folder, "family"), root);
  else python("tests/big_library.py", root, "--photos", String(photos), "--pictures", String(pictures));
  const visits = await opened(root);
  return {
    ...visits,
    async close() {
      await visits.close();
      rmSync(folder, { recursive: true, force: true });
    },
  };
}

/** Ways to visit a library that is there. */
export async function opened(root) {
  const browser = await browserOf();
  const servers = [];
  return {
    root,
    address: pathToFileURL(join(root, "index.html")).href,
    browser,
    /** Close the pages a test opened: many at once are more than a small computer can hold. */
    tidy: () => Promise.all(browser.contexts().map((context) => context.close())),
    /** Serve it with `qfoto serve`: the address, for `open(…, { at })`. */
    async serve(...options) {
      const server = spawn(PYTHON, ["-u", "-m", "qfoto", "serve", root, "--port", "0", ...options], { cwd: QFOTO });
      servers.push(server);
      return new Promise((resolve, reject) => {
        let said = "";
        server.stdout.on("data", (data) => {
          const at = (said += data).match(/http:\/\/\S+/);
          if (at) resolve(at[0]);
        });
        server.stderr.on("data", (data) => (said += data));
        server.on("exit", () => reject(new Error(said)));
      });
    },
    async close() {
      for (const server of servers) server.kill();
      await browser.close();
    },
    /** Open the gallery, from its folder or as it is served. The page must never complain, nor ask for
     * anything from elsewhere. */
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
      if (options.javaScriptEnabled !== false) await page.waitForFunction(() => window.qfoto?.gallery);
      return page;
    },
  };
}
