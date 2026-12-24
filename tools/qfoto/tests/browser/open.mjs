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

/** A made-up library in a folder of its own, removed by `close`. */
export async function library({ photos = 3000, pictures = 3 } = {}) {
  const folder = mkdtempSync(join(tmpdir(), "qfoto-"));
  const root = join(folder, "Our photos #1");
  python("tests/big_library.py", root, "--photos", String(photos), "--pictures", String(pictures));
  const browser = await playwright().chromium.launch();
  return {
    root,
    address: pathToFileURL(join(root, "index.html")).href,
    browser,
    async close() {
      await browser.close();
      rmSync(folder, { recursive: true, force: true });
    },
    /** Open the gallery. The page must never complain, nor ask for anything outside its folder. */
    async open(hash = "", options = {}) {
      const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, ...options });
      const page = await context.newPage();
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
