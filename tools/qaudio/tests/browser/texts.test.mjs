// Texts, facts and pictures of artists and albums, on their pages.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { vault } from "./open.mjs";

// The first artist of the alphabet gets a text, facts, notes and a picture; their first album a short text.
const WRITE = `
import json, sys
from pathlib import Path
sys.path.insert(0, "tests")
from audio_family import SAND
from qaudio import describe
from qaudio.vault import Vault
with Vault.open(Path(sys.argv[1])) as vault:
    ask = vault.database.execute
    name, artist, album, folder, year = ask("SELECT name_id, name, cx_album, folder, cx_year FROM cx_release JOIN cx_name USING (name_id) ORDER BY release_id LIMIT 1").fetchone()
    other, = ask("SELECT name FROM cx_name WHERE name_id <> ? AND name_id IN (SELECT name_id FROM cx_release) LIMIT 1", (name,)).fetchone()
    place = vault.folder / "about"
    place.mkdir(exist_ok=True)
    long = " ".join(["They were a band."] * 60)
    (place / "one.md").write_text(f"""---
artist: {artist}
from: Porto, <b>Portugal</b>
founded: 1974-05-01
members: ["{other} (guitar, 1974–1980)", Nobody Here]
website: https://lanterns.example/
musicbrainz: javascript:alert(1)
picture_from: https://commons.wikimedia.org/wiki/File:L
picture_by: Inês Lobo
picture_licence: CC BY 2.0
text_from: https://en.wikipedia.org/wiki/L
text_licence: CC BY-SA 4.0
my_stars: 5
looked_up: 2026-12-25
---
# X
{long}

## Later

A [link](https://elsewhere.example/) and <script>document.title = "no"</script> ![picture](https://elsewhere.example/x.png)

## Notes

Seen in *Porto*.
""", "utf-8")
    (place / "one.jpg").write_bytes(SAND)
    (place / "two.md").write_text(f"---\\nalbum: {json.dumps(album)}\\nartist: {artist}\\nreleased: 1976-03\\n---\\nTheir first.\\n", "utf-8")
    print(json.dumps([artist, other, album, year, describe.written(vault).failed]))
`;

let made, artist, other, album, year;
before(async () => {
  made = await vault({ recordings: 400, artists: 20 });
  let failed;
  [artist, other, album, year, failed] = JSON.parse(python("-c", WRITE, made.root));
  assert.deepEqual(failed, []);
});
after(() => made?.close());
afterEach(async () => made?.tidy());

test("an artist's text, facts, notes and picture", async () => {
  const page = await made.open(`#artist=${encodeURIComponent(artist)}`);
  const known = page.locator(".known");
  await known.waitFor();
  const facts = await known.locator("dl > div").evaluateAll((all) => all.map((one) => [...one.children].map((it) => it.textContent)));
  assert.deepEqual(facts, [["From", "Porto, <b>Portugal</b>"], ["Founded", "1 May 1974"], ["Members", `${other} (guitar, 1974–1980), Nobody Here`], ["My stars", "5"]]);
  assert.equal(await known.locator("dd a").count(), 1); // who is here is a link
  assert.equal((await known.locator(".links").textContent()).trim(), "Website");
  const credits = await known.locator(".credit").allTextContents();
  assert.deepEqual(credits, ["From Wikipedia, CC BY-SA 4.0", "Photo: Inês Lobo, Wikimedia Commons, CC BY 2.0"]);
  assert.equal(await known.locator(".own").textContent(), "NotesSeen in Porto.\n");
  assert.equal(await known.locator("img, script").count(), 0);
  assert.equal(await known.locator("h3").textContent(), "Later");
  const link = known.getByText("link", { exact: true });
  assert.deepEqual(await link.evaluate((one) => [one.target, one.rel]), ["_blank", "noreferrer"]);

  const height = () => known.locator(".text").evaluate((one) => one.clientHeight);
  const folded = await height();
  await known.getByRole("button", { name: "Read on" }).click();
  assert.ok((await height()) > folded + 50);
  await known.getByRole("button", { name: "Less" }).click();
  assert.equal(await height(), folded);

  const picture = page.locator(".about .portrait");
  assert.match(await picture.getAttribute("src"), /covers\/[0-9a-f]{16}-l\.jpg$/);
  assert.ok(await picture.evaluate((one) => one.decode().then(() => one.naturalWidth > 0)));

  await known.locator("dd a").click(); // to the other artist, of whom nothing is known, and back
  await page.locator("h1").getByText(other, { exact: true }).waitFor();
  assert.equal(await page.locator(".known:visible").count(), 0);
  await page.goBack();
  await known.locator("dl").waitFor();
  assert.deepEqual(page.complaints, []);
});

test("an album's text, after its songs and credits", async () => {
  const page = await made.open(`#album=${encodeURIComponent(album)}&artist=${encodeURIComponent(artist)}&year=${year}`);
  const known = page.locator(".known");
  await known.waitFor();
  assert.equal(await known.locator(".text").textContent(), "Their first.\n");
  assert.equal((await known.locator("dl").textContent()).trim(), "ReleasedMarch 1976");
  assert.ok(await known.evaluate((one) => one === one.parentElement.lastElementChild));
  assert.equal(await known.getByRole("button").count(), 0); // (a short text is not folded)
  assert.deepEqual(page.complaints, []);
});

test("artists are shown with their pictures", async () => {
  const page = await made.open("#view=artists");
  await page.locator(".tile .portrait").first().waitFor();
  assert.equal(await page.locator(".tile .portrait").count(), 1);
  assert.deepEqual(page.complaints, []);
});
