// Texts, facts and pictures of artists, on their pages.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { shows, vault } from "./open.mjs";

// The first artist gets a text, facts, notes and a picture.
const WRITE = `
import json, sys
from pathlib import Path
sys.path.insert(0, "tests")
from video_family import picture
from qvideo import describe
from qvideo.vault import Vault
with Vault.open(Path(sys.argv[1])) as vault:
    (artist,), (other,) = vault.database.execute("SELECT name FROM cx_name WHERE name_id IN (SELECT name_id FROM cx_credit WHERE role = 'artist') ORDER BY name_id LIMIT 2")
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
    (place / "one.jpg").write_bytes(picture((200, 180, 140)))
    with vault.database:
        vault.database.execute("UPDATE cx_name SET link = 'https://musicbrainz.org/artist/11111111-0000-4000-8000-000000000001\\nhttps://lanterns.example/more\\nPeople/One.html' WHERE name = ?", (artist,))
    print(json.dumps([artist, other, describe.written(vault).failed]))
`;

let made, artist, other;
before(async () => {
  made = await vault();
  let failed;
  [artist, other, failed] = JSON.parse(python("-c", WRITE, made.root));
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
  assert.deepEqual(await known.locator(".credit").allTextContents(), ["From Wikipedia, CC BY-SA 4.0", "Photo: Inês Lobo, Wikimedia Commons, CC BY 2.0"]);
  assert.equal(await known.locator(".own").textContent(), "NotesSeen in Porto.\n");
  assert.equal(await known.locator("img, script").count(), 0);
  const link = known.getByText("link", { exact: true });
  assert.deepEqual(await link.evaluate((one) => [one.target, one.rel]), ["_blank", "noreferrer"]);
  // The pages the owner named, but not the one that only says who is meant.
  assert.deepEqual(await page.locator(".elsewhere a").allTextContents(), ["lanterns.example", `${artist}: another page`]);

  const height = () => known.locator(".text").evaluate((one) => one.clientHeight);
  const folded = await height();
  const top = () => page.locator(".still, .grid a").first().evaluate((one) => one.getBoundingClientRect().top);
  const first = await top();
  await known.getByRole("button", { name: "Read on" }).click();
  assert.ok((await height()) > folded + 50 && (await top()) > first + 50);
  await known.getByRole("button", { name: "Less" }).click();
  assert.equal(await height(), folded);

  const picture = page.locator(".about .portrait");
  assert.match(await picture.getAttribute("src"), /stills\/[0-9a-f]{16}-l\.jpg$/);
  assert.ok(await picture.evaluate((one) => one.decode().then(() => one.naturalWidth > 0)));

  await known.locator("dd a").click(); // to the other artist, of whom nothing is known, and back
  await shows(page, other);
  assert.equal(await page.locator(".known:visible").count(), 0);
  await page.goBack();
  await known.locator("dl").waitFor();
  assert.deepEqual(page.complaints, []);
});

test("artists are shown with their pictures", async () => {
  const page = await made.open(`#view=artists&q=${encodeURIComponent(`artist:"${artist}"`)}`);
  await page.locator(".tile .portrait").first().waitFor();
  assert.equal(await page.locator(".tile .portrait").count(), 1);
  assert.deepEqual(page.complaints, []);
});
