// What a browser plays: the Rules, section 10, held against Chromium; and what the page does with a film it cannot play.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { browserOf, shows, vault } from "./open.mjs";

let [music, browser, folder] = [];
before(async () => {
  folder = mkdtempSync(join(tmpdir(), "qvideo kinds "));
  python("tests/kinds_page.py", folder);
  [music, browser] = await Promise.all([vault({ videos: 40 }), browserOf()]);
});
afterEach(() => music.tidy());
after(async () => {
  await Promise.all([music.close(), browser.close()]);
  rmSync(folder, { recursive: true, force: true });
});

test("whatever the Rules call playable is played, and what they call not is not", async () => {
  const page = await browser.newPage();
  await page.goto(pathToFileURL(join(folder, "index.html")).href);
  const found = await (await page.waitForFunction(() => window.found)).jsonValue();
  assert.ok(found.length > 25);
  for (const [name, rule, plays] of found) {
    if (rule === "yes") assert.equal(plays, "yes", name);
    if (rule === "no") assert.notEqual(plays, "yes", name);
  }
});

const sentence = (page) => page.locator(".why-not").textContent();
/** Have the page find another film where some of its videos are. */
const instead = (page, film, rows) => page.evaluate(([film, rows]) => {
  const { store } = qvideo.page;
  const own = store.film.bind(store);
  store.film = (row) => (rows.map((at) => store.order[at]).includes(row) ? film : own(row));
}, [pathToFileURL(join(folder, film)).href, rows]);

test("one that is asked for and cannot be played says so; so does one whose sound alone could be", async () => {
  for (const film of ["DV and uncompressed sound.dv", "H.265 and AAC.mp4", "nothing.mp4"]) {
    const page = await music.open("#view=videos");
    await instead(page, film, [0]);
    await page.locator(".clip").first().click();
    await page.locator(".why-not").waitFor();
    assert.match(await sentence(page), /cannot play this video/, film);
    assert.equal(await page.evaluate(() => qvideo.page.player.playing || !qvideo.page.player.film.paused), false);
    await page.locator(".clip").nth(1).click(); // (another one is played as ever)
    await page.waitForFunction(() => qvideo.page.player.film.currentTime > 0.05);
    assert.equal(await page.locator(".why-not").isVisible(), false);
  }
});

test("one that follows another is passed over, with a note", async () => {
  const page = await music.open("#view=videos");
  await instead(page, "H.265 and AAC.mov", [1]);
  const [, passed, next] = await page.locator(".clip .name").allTextContents();
  await page.locator(".clip").first().click();
  await page.waitForFunction(() => qvideo.page.player.film.currentTime > 0.05);
  await page.evaluate(() => qvideo.page.next());
  await shows(page, next);
  assert.equal(await page.locator(".notes p").textContent(), `“${passed}” was passed over: this browser cannot play it.`);
  await page.waitForFunction(() => qvideo.page.player.film.currentTime > 0.05);
});
