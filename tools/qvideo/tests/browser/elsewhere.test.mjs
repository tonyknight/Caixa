// A vault that is part of something else: pages elsewhere about someone, the way back, and the lasting links that lead here.
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { library, serve, shows } from "./open.mjs";

const SAY = `
import sys
from pathlib import Path
sys.path.insert(0, "src")
from qvideo import answers, follow, index, tags
from qvideo.everyone import Everyone
from qvideo.rows import Rows
from qvideo.vault import Vault
root = Path(sys.argv[1])
def say(folder, what):
    with Vault.open(root / folder) as vault:
        [name] = vault.database.execute(f"SELECT {what} LIMIT 1")
        links = ["../../People/One%20%231.html", "https://one.example/", "https://www.wikidata.org/wiki/Q1", "Notes.html", "../../Video/index.html#vault=Other%20Videos&artist=X"]
        if folder == "Music Videos":
            answers.write(vault.folder / answers.FILE, answers.Answers(links={name[0]: links}))
        tags.write_people(vault.folder / tags.PEOPLE, [] if folder == "Music Videos" else [tags.Person("One of Us", (name[0],), links[0])], tags.Back("Caixa", "../../index.html"))
        follow.follow(vault)
        with vault.database:
            Rows(vault.database, Everyone(vault.database, answers.read(vault.folder / answers.FILE)), vault.root).settle()
        index.write(vault)
        print("\\t".join(name))
say("Music Videos", "name, substr(film_sha256, 1, 16), cx_title FROM cx_video JOIN cx_credit USING (video_id) JOIN cx_name USING (name_id) WHERE plays = 'yes'")
say("Home Videos", "tag, substr(film_sha256, 1, 16), file_path FROM cx_video JOIN cx_video_tag USING (video_id) JOIN cx_tag USING (tag_id) WHERE kind = 'person'")
`;
const US = "One of Us";

let made, artist, person;
before(async () => {
  made = await library();
  const box = join(made.root, "..");
  [artist, person] = python("-c", SAY, made.root).trim().split("\n").map((line) => line.split("\t"));
  mkdirSync(join(box, "People"));
  writeFileSync(join(box, "index.html"), "<title>The box</title>");
  const to = (where, hash) => `<a href="${where}index.html#${hash}">${hash}</a>`;
  const at = "../Video/";
  const links = [
    to(`${at}Music%20Videos/`, `artist=${encodeURIComponent(artist[0])}`),
    to(at, `vault=Home%20Videos&person=${encodeURIComponent(US)}`),
    to(`${at}Home%20Videos/`, `person=${encodeURIComponent(person[0])}`), // (by a name of theirs)
    to(`${at}Music%20Videos/`, `video=${artist[1]}`),
    to(`${at}Home%20Videos/`, `video=${person[1].padEnd(64, "0")}`),
  ];
  writeFileSync(join(box, "People/One #1.html"), `<title>One</title>${links.join("\n")}`);
});
after(() => made?.close());
afterEach(() => made?.tidy());

const folder = (path) => pathToFileURL(join(made.root, path)).href;
const back = (page) => page.getByRole("link", { name: "Caixa", exact: true });

test("a page elsewhere, and from there to what lasts here", async () => {
  const page = await made.open(`#artist=${encodeURIComponent(artist[0])}`, { at: folder("Music Videos/index.html") });
  const links = page.locator(".elsewhere a");
  assert.deepEqual(await links.allTextContents(), [`${artist[0]} in Caixa`, "one.example", `${artist[0]} in Caixa`, `${artist[0]} in Other Videos`]);
  const theirs = await made.open(`#person=${encodeURIComponent(US)}`, { at: folder("Home Videos/index.html") });
  await shows(theirs, US);
  assert.deepEqual(await theirs.locator(".elsewhere a").allTextContents(), [`${US} in Caixa`]);

  const [other] = await Promise.all([page.waitForEvent("popup"), links.first().click()]);
  await other.waitForLoadState();
  assert.equal(await other.title(), "One");
  const from = other.locator("a");
  for (const [k, title] of [[0, artist[0]], [1, US], [2, US]]) {
    await from.nth(k).click();
    await shows(other, title);
    await other.goBack();
  }
  for (const [k, mark] of [[3, artist[1]], [4, person[1]]]) {
    await from.nth(k).click();
    await other.waitForFunction((mark) => window.qvideo?.page?.state?.video?.startsWith(mark) && document.querySelector(".stage video, video"), mark);
    await other.goBack();
  }
});

test("the way back, beside the video when that plays", async () => {
  for (const at of ["Music Videos/index.html", "Home Videos/index.html", "index.html"]) {
    const page = await made.open("", { at: folder(at) });
    await back(page).click();
    await page.waitForURL(/index\.html$/);
    assert.equal(await page.title(), "The box");
  }
  const page = await made.open("#view=videos", { at: folder("Music Videos/index.html") });
  await page.evaluate(() => { const { page } = qvideo; page.setVolume(0); page.play(page.store, page.store.order, 0); });
  await page.waitForFunction(() => qvideo.page.player.playing);
  await page.goBack(); // (small, in the corner)
  const [other] = await Promise.all([page.waitForEvent("popup"), back(page).click()]);
  await other.waitForLoadState();
  assert.equal(await other.title(), "The box");
  assert.ok(await page.evaluate(() => qvideo.page.player.playing));
});

test("served, what lies outside is left out", async () => {
  const served = await serve(join(made.root, "Music Videos"));
  try {
    const page = await made.open(`#artist=${encodeURIComponent(artist[0])}`, { at: served.address });
    assert.deepEqual(await page.locator(".elsewhere a").evaluateAll((all) => all.map((one) => one.href)), ["https://one.example/", `${served.address}Notes.html`]);
    assert.equal(await back(page).count(), 0);
    assert.deepEqual(page.complaints, []);
    // (a program that serves what is around the vault as well says so)
    const leads = (around) => page.evaluate((around) => ((qvideo.around = around), qvideo.elsewhere("../../index.html", qvideo.page.store.base)), around);
    assert.equal(await leads(false), null);
    assert.ok((await leads(true)).endsWith("index.html"));
  } finally {
    await served.stop();
  }
});
