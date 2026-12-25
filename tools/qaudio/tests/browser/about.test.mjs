// The page of an artist, and of an album: everything about them in one place.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { vault } from "./open.mjs";

let made;
after(() => made?.close());
afterEach(async () => made?.tidy());

const headings = (page) => page.locator(".middle h2").allTextContents();
const credits = (page) => page.locator(".credits").evaluate((all) => Object.fromEntries([...all.querySelectorAll("dt")].map((one) => [one.textContent, one.nextElementSibling.textContent])));
/** Give some songs credits, in the vault itself. */
const CREDIT = `
import sys
from pathlib import Path
from qaudio import index
from qaudio.vault import Vault
with Vault.open(Path(sys.argv[1])) as vault, vault.database:
    who = {name: vault.database.execute("INSERT INTO cx_name (name, name_key, sort_name) VALUES (?, ?, ?) RETURNING name_id", (name, name.lower(), name)).fetchone()[0] for name in ("Rui Prado", "Eva Lume")}
    songs = [one for (one,) in vault.database.execute("SELECT recording_id FROM cx_recording WHERE release_id = 1 ORDER BY cx_track_number")]
    other = vault.database.execute("SELECT min(recording_id) FROM cx_recording WHERE release_id = 9").fetchone()[0]
    for one in [*songs, other]:
        vault.database.execute("INSERT INTO cx_credit VALUES (?, 'performer', 1, ?, 'Rui Prado', 'trumpet')", (one, who["Rui Prado"]))
    vault.database.execute("INSERT INTO cx_credit VALUES (?, 'producer', 1, ?, 'Eva Lume', NULL)", (songs[1], who["Eva Lume"]))
    vault.database.execute("UPDATE cx_release SET cx_release_type = 'ep' WHERE release_id = 2")
    vault.database.commit()
    index.write(vault)
`;
before(async () => {
  made = await vault({ recordings: 400, artists: 20 });
  python("-c", CREDIT, made.root);
});

const everyone = (page) => page.waitForFunction(() => qaudio.page.store.others.size && document.querySelector(".middle .credits"));

test("an artist: facts, albums by year, those of others, who they played with, and what they did", async () => {
  const page = await made.open();
  const artist = await page.evaluate(() => {
    const { store } = qaudio.page;
    return { name: store.names.name[store.albums.of[0]], albums: store.albums.by.of(store.albums.of[0]).length, songs: store.of(store.albums.of[0]).length };
  });
  await page.goto(`${made.address}#artist=${artist.name}`);
  await page.waitForFunction(() => [...document.querySelectorAll("h2")].some((one) => one.textContent === "Played with"));
  const said = (await page.locator(".about p.quiet").allTextContents())[1];
  assert.match(said, new RegExp(`^${artist.albums} albums? · ${artist.songs} songs · .* · \\d{4}(–\\d{4})?$`));
  const years = await page.locator(".tiles").first().locator(".more").allTextContents();
  assert.deepEqual(years.map((one) => one.slice(0, 4)), years.map((one) => one.slice(0, 4)).sort());
  assert.ok(years.some((one) => one.endsWith(" · EP")), years.join(", "));
  const with_ = page.getByRole("list", { name: "Played with" });
  await with_.getByText("Rui Prado").click();
  await page.waitForFunction(() => document.querySelector("h1").textContent === "Rui Prado");
  await everyone(page);
  assert.deepEqual(await headings(page), ["Played with", "Credits"]); // no songs of their own
  const { Performer } = await credits(page);
  assert.match(Performer, /^trumpet · \d+ songs on .+, .+$/);
  const [many] = /\d+/.exec(Performer);
  await page.locator(".credits a").first().click();
  await page.waitForFunction(() => document.querySelector(".list"));
  assert.equal(await page.locator(".list").getAttribute("aria-rowcount"), many);
  assert.deepEqual(page.complaints, []);
});

test("an album: its songs, and who did what on which of them", async () => {
  const page = await made.open();
  const { album, songs } = await page.evaluate(() => {
    const { store } = qaudio.page;
    const one = [...store.albums.title.keys()].find((album) => store.albums.folder[album].endsWith(store.albums.title[album]) && store.albums.title[album].endsWith(" 1"));
    return { album: store.albums.title[one], songs: store.inAlbum.of(one).length };
  });
  await page.goto(`${made.address}#album=${album}`);
  await everyone(page);
  assert.equal(await page.locator(".rows .song").count(), songs);
  const said = await credits(page);
  assert.equal(said.Performer, "Rui Prado trumpet"); // on all of them
  assert.equal(said.Producer, "Eva Lume on 2");
  await page.locator(".about p.quiet a").first().click(); // the year
  await page.locator(".years").waitFor();
  assert.deepEqual(page.complaints, []);
});

test("without a cover, a year or songs of their own, nothing is missing", async () => {
  python("-c", `
import sys
from pathlib import Path
from qaudio import index
from qaudio.vault import Vault
with Vault.open(Path(sys.argv[1])) as vault, vault.database:
    vault.database.execute("UPDATE cx_release SET cover = NULL, cx_year = NULL WHERE release_id = 3")
    vault.database.execute("UPDATE cx_recording SET cover = NULL, cx_date = NULL WHERE release_id = 3")
    vault.database.commit()
    index.write(vault)
`, made.root);
  const page = await made.open();
  const album = await page.evaluate(() => qaudio.page.store.albums.title.find((one) => one.endsWith(" 3")));
  await page.goto(`${made.address}#album=${album}`);
  await page.waitForFunction((album) => document.querySelector("h1").textContent === album, album);
  assert.equal(await page.locator(".about .picture.letters").count(), 1);
  assert.doesNotMatch((await page.locator(".about p.quiet").allTextContents())[1], /undefined|null|NaN|^0/);
  assert.deepEqual(page.complaints, []);
});
