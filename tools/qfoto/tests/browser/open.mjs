// A library in a real browser, opened from its folder. Used by every test here.
import { mkdtempSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { python } from "../gallery/load.mjs";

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

/** A made-up library in a folder of its own, removed by `close`. */
export async function library({ photos = 3000, pictures = 3 } = {}) {
  const folder = mkdtempSync(join(tmpdir(), "qfoto-"));
  const root = join(folder, "Our photos #1");
  python("tests/big_library.py", root, "--photos", String(photos), "--pictures", String(pictures));
  const browser = await browserOf();
  return {
    root,
    address: pathToFileURL(join(root, "index.html")).href,
    browser,
    /** Close the pages a test opened: many at once are more than a small computer can hold. */
    tidy: () => Promise.all(browser.contexts().map((context) => context.close())),
    async close() {
      await browser.close();
      rmSync(folder, { recursive: true, force: true });
    },
    /** Open the gallery. The page must never complain, nor ask for anything outside its folder. */
    async open(hash = "", options = {}) {
      const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, ...options });
      const page = await context.newPage();
      page.setDefaultTimeout(10000);
      page.complaints = [];
      page.on("pageerror", (error) => page.complaints.push(String(error)));
      page.on("console", (message) => message.type() === "error" && page.complaints.push(message.text()));
      page.on("request", (request) => {
        if (!request.url().startsWith(pathToFileURL(root).href)) page.complaints.push(`asked for ${request.url()}`);
      });
      await page.goto(this.address + hash);
      if (options.javaScriptEnabled !== false) await page.waitForFunction(() => window.qfoto?.gallery);
      return page;
    },
  };
}
