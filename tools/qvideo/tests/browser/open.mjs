// A vault in a real browser, opened from its folder. Used by every test here.
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { pathToFileURL } from "node:url";
import { PYTHON, python, QVIDEO } from "../page/load.mjs";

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

/** `qvideo serve` for a vault or a library: `{ address, stop }`. */
export const serve = (root, ...options) => serving("-m", "qvideo", "serve", root, "--port", "0", ...options);

/** Python with these words, which serves something and says where. */
export async function serving(...words) {
  const run = spawn(PYTHON, ["-u", ...words], { cwd: QVIDEO, env: { ...process.env, PYTHONPATH: join(QVIDEO, "src") } });
  let said = "";
  run.stderr.on("data", (data) => (said += data));
  const address = await new Promise((found, failed) => {
    run.stdout.on("data", (data) => {
      const at = /http:\/\/\S+/.exec((said += data));
      if (at) found(at[0]);
    });
    run.on("exit", () => failed(new Error(said)));
  });
  const ended = new Promise((done) => run.on("exit", done));
  return { address, port: new URL(address).port, stop: () => (run.kill("SIGINT"), ended) };
}

const MAKE = `
import sys
from pathlib import Path
sys.path.insert(0, "tests")
import large_video_vault
from qvideo import index
from qvideo.vault import Vault
with Vault.open(large_video_vault.build(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), float(sys.argv[4]))) as vault:
    index.write(vault)
    print(vault.root)
`;

/** A made-up vault in a folder of its own, removed by `close`: `music` or `home` videos, each a film of `long` seconds. */
export async function vault({ purpose = "music", videos = 600, long = 4 } = {}) {
  const folder = mkdtempSync(join(tmpdir(), "qvideo #1 "));
  const visits = await opened(python("-c", MAKE, folder, purpose, String(videos), String(long)).trim());
  return {
    ...visits,
    async close() {
      await visits.close();
      rmSync(folder, { recursive: true, force: true });
    },
  };
}

/** Two made-up vaults beside each other, `Music Videos` and `Home Videos`: the library is the folder around them. */
export async function library({ videos = 600, long = 4 } = {}) {
  const folder = mkdtempSync(join(tmpdir(), "qvideo #2 "));
  const [root] = ["music", "home"].map((purpose) => dirname(python("-c", MAKE, folder, purpose, String(videos), String(long)).trim()));
  const visits = await opened(root);
  return {
    ...visits,
    async close() {
      await visits.close();
      rmSync(folder, { recursive: true, force: true });
    },
  };
}

const KEEP = `
import sys
from pathlib import Path
from qvideo import index, playlists
from qvideo.vault import Vault
with Vault.open(Path(sys.argv[1])) as vault:
    report = playlists.keep(vault)
    assert not report.failed, report.failed
    index.write(vault)
`;
/** Put a playlist into a vault's folder, `{ title, track, … }` or the text of its file; without one, what is there is looked at again. */
export function put(root, name, playlist) {
  if (name) {
    mkdirSync(join(root, "Playlists"), { recursive: true });
    writeFileSync(join(root, "Playlists", name), typeof playlist === "string" ? playlist : JSON.stringify({ playlist }));
  }
  python("-c", KEEP, root);
}

/** Wait until the page shows this. */
export const shows = (page, title) => page.waitForFunction((title) => document.querySelector("h1")?.textContent === title, title);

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
      if (options.javaScriptEnabled !== false) await page.waitForFunction(() => (window.qvideo?.page?.store ?? window.qvideo?.page?.now)?.whole);
      return page;
    },
  };
}
