// A vault that is part of something else: pages elsewhere about someone, the way back, and the lasting links that lead here.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { library, serve } from "./open.mjs";

const SAY = `
import sys
from pathlib import Path
sys.path.insert(0, "src")
from qaudio import answers, bring, index
from qaudio.vault import Vault
root = Path(sys.argv[1])
def say(folder, views, **said):
    with Vault.open(root / folder) as vault:
        [name] = vault.database.execute(f"SELECT name, substr(sound_sha256, 1, 16), cx_title FROM cx_recording JOIN {views} LIMIT 1")
        answers.write(vault.folder / answers.FILE, answers.Answers(links={name[0]: ["../../People/One%20%231.html", "https://one.example/", "https://www.wikidata.org/wiki/Q1", "Notes.html", "../../Video/index.html#vault=Other%20Videos&artist=X"]}, **said))
        bring.follow(vault)
        index.write(vault)
        print("\\t".join(name))
say("Music", "cx_credit USING (recording_id) JOIN cx_name USING (name_id)", back=answers.Back("Caixa", "../../index.html"))
say("Radio", "cx_name ON name_id = show_id")
`;

let made, artist, show;
before(async () => {
  made = await library();
  const box = join(made.root, "..");
  [artist, show] = python("-c", SAY, made.root).trim().split("\n").map((line) => line.split("\t"));
  mkdirSync(join(box, "People"));
  writeFileSync(join(box, "index.html"), "<title>The box</title>");
  const to = (where, hash) => `<a href="${where}index.html#${hash}">${hash}</a>`;
  const name = encodeURIComponent(artist[0]);
  const links = [to("../Audio/Music/", `artist=${name}`), to("../Audio/Music/", `recording=${artist[1]}`), to("../Audio/", `vault=Radio&show=${encodeURIComponent(show[0])}`), to("../Audio/Radio/", `recording=${show[1].padEnd(64, "0")}`)];
  writeFileSync(join(box, "People/One #1.html"), `<title>One</title>${links.join("\n")}`);
});
after(() => made?.close());
afterEach(() => made?.tidy());

const heading = (page, name) => page.getByRole("heading", { level: 1, name, exact: true });
const folder = (path) => pathToFileURL(join(made.root, path)).href;

test("a page elsewhere, and from there to what lasts here", async () => {
  const page = await made.open(`#artist=${encodeURIComponent(artist[0])}`, { at: folder("Music/index.html") });
  const links = page.locator(".elsewhere a");
  assert.deepEqual(await links.allTextContents(), [`${artist[0]} in Caixa`, "one.example", `${artist[0]} in Caixa`, `${artist[0]} in Other Videos`]);
  const [other] = await Promise.all([page.waitForEvent("popup"), links.first().click()]);
  await other.waitForLoadState();
  assert.equal(await other.title(), "One");
  const from = other.locator("a");
  for (const [k, name] of [[0, artist[0]], [2, show[0]]]) {
    await from.nth(k).click();
    await heading(other, name).waitFor();
    await other.goBack();
  }
  for (const [k, title] of [[1, artist[2]], [3, show[2]]]) {
    await from.nth(k).click();
    await other.waitForFunction((title) => window.qaudio?.page?.store?.whole && document.querySelector(".song[aria-selected=true]")?.textContent.includes(title), title);
    await other.goBack();
  }
});

test("the way back, beside the music when that plays", async () => {
  for (const at of ["Music/index.html", "index.html"]) {
    const page = await made.open("", { at: folder(at) });
    const back = page.getByRole("navigation").getByRole("link", { name: "Caixa", exact: true });
    await back.click();
    await page.waitForURL(/index\.html$/);
    assert.equal(await page.title(), "The box");
  }
  const page = await made.open("#view=songs", { at: folder("Music/index.html") });
  await page.evaluate(() => qaudio.page.setVolume(0));
  await page.locator(".song[id]").first().locator(".length").dblclick();
  await page.waitForFunction(() => qaudio.page.player.playing);
  const [other] = await Promise.all([page.waitForEvent("popup"), page.getByRole("link", { name: "Caixa", exact: true }).click()]);
  assert.equal(await other.title(), "The box");
  assert.ok(await page.evaluate(() => qaudio.page.player.playing));
});

test("served, what lies outside is left out", async () => {
  const served = await serve(join(made.root, "Music"));
  try {
    const page = await made.open(`#artist=${encodeURIComponent(artist[0])}`, { at: served.address });
    assert.deepEqual(await page.locator(".elsewhere a").evaluateAll((all) => all.map((one) => one.href)), ["https://one.example/", `${served.address}Notes.html`]);
    assert.equal(await page.getByRole("link", { name: "Caixa", exact: true }).count(), 0);
    assert.deepEqual(page.complaints, []);
    // (a program that serves what is around the vault as well says so)
    const leads = (around) => page.evaluate((around) => ((qaudio.around = around), qaudio.page.store.back?.link), around);
    assert.deepEqual([await leads(false), await leads(true)], [undefined, "../../index.html"]);
  } finally {
    await served.stop();
  }
});
