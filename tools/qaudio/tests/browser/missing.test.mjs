// Who has no photo or no text, and why, in the served page.
import assert from "node:assert/strict";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { serving, vault } from "./open.mjs";

let made;
let served;

// A vault of its own, in which some were looked up; nothing is asked of anyone.
const LOOKED_UP = `
import sys
from pathlib import Path
sys.path[:0] = ["src", "tests"]
import large_vault
from qaudio import cli, index
from qaudio.lookup import found
from qaudio.lookup.wanted import wanted
from qaudio.vault import Vault
with Vault.open(large_vault.build(Path(sys.argv[1]), 400, 60, 4)) as vault:
    vault.config.look_up = True
    ways = {"state": "found", "language": "en", "wikidata": "Q1", "ways": 2}
    for at, one in enumerate([one for one in wanted(vault) if one.kind == "artist"]):
        albums = {album.key: {"title": album.title} for album in one.albums}
        said = [{"state": "nobody"}, dict(ways), {"state": "check", "candidates": [{"id": "Q1", "name": one.name}]}][min(at, 2)]
        found.write(vault, one, {**said, "albums": albums, "songs": one.songs, "records": []}, {})
    index.write(vault)
    root = vault.root
cli.main(["serve", str(root), "--port", "0"])
`;

before(async () => {
  made = await vault({ recordings: 20, artists: 3 });
  served = await serving("-c", LOOKED_UP, join(made.root, "../../Looked up"));
});
after(async () => {
  await served?.stop();
  await made?.close();
});
afterEach(() => made?.tidy());

const headings = (page) => page.locator("h2.with").allTextContents();

test("those without a photo stand there with the reason, and a click leads to them", async () => {
  const page = await made.open("", { at: served.address });
  await page.locator(".side").getByRole("link", { name: "What's missing" }).click();
  await page.getByRole("heading", { level: 1, name: "What's missing" }).waitFor();
  await page.locator("h2.with").first().waitFor();
  const all = await page.evaluate(() => qaudio.page.store.centred().length);
  assert.equal(await page.locator("header.top p").textContent(), `${all} artists without a photo`);
  assert.deepEqual(await headings(page), [`Only you can say who is meant${all - 2}`, "No free photo1", "Not known to MusicBrainz1"]);
  assert.match(await page.locator(".why").nth(1).textContent(), /neither Wikidata nor Wikipedia/);
  assert.equal(await page.locator(".why").first().getByRole("link").getAttribute("href"), "#view=check");
  // As everywhere, only what is on the screen is drawn; back from an artist, one is where one was.
  assert.ok((await page.locator(".tile").count()) < all);
  await page.locator(".middle").evaluate((middle) => middle.scrollTo(0, 700));
  await page.waitForFunction(() => qaudio.page.top === 700); // (it has noticed)
  await page.locator(".tile").nth(8).evaluate((tile) => tile.click()); // (a click of the test's own would scroll)
  await page.locator("header.about").waitFor();
  await page.goBack();
  await page.waitForFunction(() => document.querySelector(".middle").scrollTop === 700);
  await page.getByRole("link", { name: "No text" }).click();
  await page.getByText(`${all} artists without a text`).waitFor();
  assert.ok((await headings(page)).includes("No article1"));
  assert.deepEqual(page.complaints, []);
});

test("from its folder, the page says how to see it", async () => {
  const page = await made.open("#view=missing");
  await page.getByText("Open the vault with the service to see it: qaudio serve").waitFor();
  assert.equal(await page.locator(".side").getByRole("link", { name: "What's missing" }).count(), 0);
});
