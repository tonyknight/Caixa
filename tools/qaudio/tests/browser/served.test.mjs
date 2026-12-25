// What the service adds: what one does is kept in the vault, and nothing of it is lost while the service is away.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { library, serve, serving, vault } from "./open.mjs";
import { python } from "../page/load.mjs";

let made;
let served;
before(async () => {
  made = await vault({ recordings: 300, artists: 20 });
  served = await serve(made.root);
});
after(async () => {
  await served?.stop();
  await made?.close();
});
afterEach(() => made?.tidy());

const open = (hash = "", about = {}) => made.open(hash, { at: served.address, ...about });
/** Until everything is sent. */
const sent = (page) => page.waitForFunction(() => qaudio.page.stores.every(({ service }) => !service.sending && !service.waits && service.timer === undefined));
const answer = async (page, name, press) => {
  const dialog = page.getByRole("dialog");
  if (name !== undefined) await dialog.getByLabel("Name").fill(name);
  await dialog.getByRole("button", { name: press }).click();
  await dialog.waitFor({ state: "detached" });
};
const playlists = () => (existsSync(join(made.root, "Playlists")) ? readdirSync(join(made.root, "Playlists")).sort() : []);
const tracks = (name) => JSON.parse(readFileSync(join(made.root, "Playlists", name), "utf-8")).playlist.track.map(({ title }) => title);
/** A place in a line that is no link. */
const cell = (page, line) => page.locator(".song[id]").nth(line).locator(".cell.length");
const titles = (page) => page.locator(".song[id] .name").allTextContents();

test("the page is as from the folder, and nothing in it is refused", async () => {
  const page = await open();
  assert.equal(await page.evaluate(() => qaudio.served), "changes");
  await page.locator(".tile").first().click();
  await page.locator(".song[id]").first().waitFor();
  await page.goto(`${served.address}#view=songs`);
  await cell(page, 0).dblclick();
  await page.waitForFunction(() => qaudio.page.player.time > 0.2);
  await page.evaluate(() => document.fonts.ready);
  assert.deepEqual(page.complaints, []);
});

test("a playlist is made, filled, put in order, named and removed, all in its file", async () => {
  const page = await open("#view=songs");
  const first = (await titles(page)).slice(0, 3);
  await cell(page, 0).click();
  await cell(page, 2).click({ modifiers: ["Shift"] });
  await cell(page, 1).click({ button: "right" });
  await page.getByRole("menuitem", { name: "Add to a playlist …" }).click();
  await page.getByRole("menuitem", { name: "New playlist …" }).click();
  await answer(page, "On the road", "Save");
  await page.getByText("“On the road” is a playlist now.").waitFor();
  await sent(page);
  assert.deepEqual([playlists(), tracks("On the road.json")], [["On the road.json"], first]);
  await page.locator(".side").getByRole("link", { name: "On the road" }).click();
  await cell(page, 0).click();
  await page.keyboard.press("Alt+ArrowDown");
  await sent(page);
  assert.deepEqual(tracks("On the road.json"), [first[1], first[0], first[2]]);
  assert.deepEqual(await titles(page), [first[1], first[0], first[2]]);
  assert.equal(await page.getByText("In this browser only").count(), 0);
  await page.keyboard.press("Delete");
  await sent(page);
  assert.deepEqual(tracks("On the road.json"), [first[1], first[2]]);
  await page.getByRole("button", { name: "More", exact: true }).click();
  await page.getByRole("menuitem", { name: "Name and note …" }).click();
  await page.getByRole("dialog").getByLabel("Note").fill("Two\nlines");
  await answer(page, "Going home", "Save");
  await page.getByRole("heading", { name: "Going home" }).waitFor();
  await sent(page);
  assert.deepEqual(playlists(), ["Going home.json"]);
  assert.deepEqual(await page.evaluate(() => [qaudio.page.store.lists.own.length, localStorage.getItem(`qaudio lists ${qaudio.page.store.said.vault}`)]), [0, "[]"]);
  await page.reload();
  await page.getByRole("heading", { name: "Going home" }).waitFor();
  assert.deepEqual(await titles(page), [first[1], first[2]]);
  assert.equal(await page.getByText("Two lines").count(), 1);
  await page.getByRole("button", { name: "More", exact: true }).click();
  await page.getByRole("menuitem", { name: "Delete …" }).click();
  await answer(page, undefined, "Delete");
  await page.getByRole("heading", { name: "Playlists" }).waitFor();
  await sent(page);
  assert.deepEqual(playlists(), []);
  assert.deepEqual(page.complaints, []);
});

test("many changes at once end as they are seen", async () => {
  const page = await open("#view=playlists");
  const seen = await page.evaluate(() => {
    const { store } = qaudio.page;
    const list = store.lists.make("Quick", { rows: [0] });
    for (let row = 1; row < 40; row++) setTimeout(() => store.lists.add(store.lists.named("Quick"), [row]), row * 5);
    store.lists.drop(store.lists.make("Never", { rows: [1] }));
    setTimeout(() => store.lists.make("Short", { rows: [2] }), 20);
    setTimeout(() => store.lists.drop(store.lists.named("Short")), 24);
    return new Promise((done) => setTimeout(() => done([...store.lists.rows(store.lists.named("Quick"))].map((row) => store.title(row))), 400));
  });
  await sent(page);
  assert.equal(seen.length, 40);
  assert.deepEqual([playlists(), tracks("Quick.json")], [["Quick.json"], seen]);
  assert.deepEqual(page.complaints, []);
});

test("a playlist that somebody puts there is shown when one comes back; one that was changed meanwhile is not lost", async () => {
  const page = await open("#view=playlists");
  const back = () => page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  mkdirSync(join(made.root, "Playlists"), { recursive: true });
  const write = (songs) => writeFileSync(join(made.root, "Playlists/By hand.json"), JSON.stringify({ playlist: { title: "By hand", track: songs } }));
  const [one, other] = await page.evaluate(() => [0, 1].map((row) => ({ title: qaudio.page.store.title(row), creator: qaudio.page.store.names.name[qaudio.page.store.who(row, "artist")[0]] })));
  write([one]);
  await back();
  await page.locator(".side").getByRole("link", { name: "By hand" }).click();
  await page.locator(".song[id]").first().waitFor();
  write([other, other]);
  await page.evaluate(() => qaudio.page.store.lists.add(qaudio.page.store.lists.named("By hand"), [5]));
  await page.getByText("was changed in its file meanwhile").waitFor();
  await sent(page);
  assert.deepEqual(tracks("By hand.json"), [other.title, other.title]);
  assert.deepEqual(await titles(page), [other.title, other.title]);
  assert.deepEqual(page.complaints, []);
});

test("stars are given in the list, with the keys, in the menu and for what plays", async () => {
  const page = await open("#view=songs");
  const five = () => page.evaluate(() => qaudio.page.store.stars.filter((many) => many === 5).length);
  const before = await five();
  const stars = () => page.evaluate(() => [0, 1, 2].map((line) => qaudio.page.store.stars[qaudio.page.blocks.find((block) => block.several).lines[line]]));
  const rate = page.locator(".song[id]").nth(0).locator(".rate");
  const { width } = await rate.boundingBox();
  await rate.click({ position: { x: width * 0.7, y: 5 } });
  assert.deepEqual(await stars(), [4, 0, 0]);
  await cell(page, 1).click();
  await page.keyboard.press("Shift+ArrowDown");
  await page.keyboard.press("3");
  assert.deepEqual(await stars(), [4, 3, 3]);
  await cell(page, 1).click({ button: "right" });
  await page.getByRole("menuitem", { name: "Stars …" }).click();
  await page.getByRole("menuitemradio", { name: "★★★★★" }).click();
  assert.deepEqual(await stars(), [4, 5, 5]);
  await rate.click({ position: { x: width * 0.7, y: 5 } });
  assert.deepEqual(await stars(), [0, 5, 5]);
  await cell(page, 0).dblclick();
  await page.locator(".player").getByRole("button", { name: "Stars: none" }).click();
  await page.getByRole("menuitemradio", { name: "★★", exact: true }).click();
  await page.locator(".player").getByRole("button", { name: "Stars: 2 of 5" }).waitFor();
  await sent(page);
  await page.goto(`${served.address}?again#q=stars:5`);
  await page.waitForFunction(() => window.qaudio?.page?.store?.whole);
  const found = await page.evaluate(() => qaudio.page.rows(qaudio.page.store, { q: "stars:5" }).length);
  assert.deepEqual([await five(), found], [before + 2, before + 2]);
  assert.deepEqual(page.complaints, []);
});

test("what is heard is written down, with its time", async () => {
  const page = await open("#view=songs");
  await cell(page, 7).dblclick();
  await page.waitForFunction(() => qaudio.page.counted); // (after two of its four seconds)
  await sent(page);
  const year = String(new Date().getUTCFullYear());
  const lines = readFileSync(join(made.root, `.qaudio/plays/${year}.jsonl`), "utf-8").trim().split("\n");
  const last = JSON.parse(lines.at(-1));
  const [mark, plays] = await page.evaluate(() => [qaudio.page.store.mark(qaudio.page.current.row), qaudio.page.store.plays[qaudio.page.current.row]]);
  assert.ok(last.sound.startsWith(mark) && Math.abs(Date.now() - Date.parse(last.played)) < 10000);
  await page.reload();
  await page.waitForFunction(() => window.qaudio?.page?.store?.whole);
  assert.equal(await page.evaluate((mark) => qaudio.page.store.plays[qaudio.page.store.findAll([mark])[0]], mark), plays);
  assert.deepEqual(page.complaints, []);
});

test("while the service is away, or an import runs, nothing is lost", async () => {
  const page = await open("#view=songs");
  const port = served.port;
  await served.stop();
  await page.evaluate(() => {
    const { store } = qaudio.page;
    qaudio.page.give(store, [20], 4);
    store.lists.make("While away", { rows: [20, 21] });
    store.service.played(store.mark(20));
  });
  await page.getByText("qaudio serve does not answer").waitFor();
  served = await serve(made.root, "--port", port);
  assert.equal(served.port, port);
  await sent(page);
  assert.ok(playlists().includes("While away.json"));
  // An import holds the vault. The page is closed meanwhile, and opened again.
  const holds = python("-c", "import sys\nfrom qaudio.vault import Vault\nwith Vault.open(sys.argv[1]) as v: print(v.database.execute('SELECT stars FROM cx_listening WHERE stars = 4').fetchall())", made.root);
  assert.match(holds, /4\.0/);
  await page.route("**/changes", (route) => route.fulfill({ status: 503, contentType: "application/json", body: '{"wrong": "qaudio is working on this vault."}' }));
  await page.evaluate(() => qaudio.page.give(qaudio.page.store, [30], 1));
  await page.waitForFunction(() => qaudio.page.store.service.failures > 0);
  await page.reload();
  await page.waitForFunction(() => window.qaudio?.page?.store?.whole);
  assert.equal(await page.evaluate(() => qaudio.page.store.stars[30]), 1, "the browser remembers it");
  await page.unroute("**/changes");
  await sent(page);
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await page.waitForFunction(() => window.qaudio?.page?.store?.whole);
  assert.equal(await page.evaluate(() => qaudio.page.store.stars[30]), 1, "and the vault has it");
});

test("read-only, it is as from the folder", async () => {
  const service = await serve(made.root, "--read-only");
  try {
    const page = await made.open("#view=songs", { at: service.address });
    assert.equal(await page.evaluate(() => qaudio.page.store.service), null);
    await cell(page, 0).click({ button: "right" });
    assert.equal(await page.getByRole("menuitem", { name: "Stars …" }).count(), 0);
    assert.deepEqual(page.complaints, []);
  } finally {
    await service.stop();
  }
});

test("notes are written on the page of an artist, an album and a show, into their files", async () => {
  const page = await open("#view=artists");
  await page.locator(".tile").first().click();
  await page.locator("header.about").waitFor();
  const name = await page.locator("h1").textContent();
  const write = async (text, press = "Save") => {
    const field = page.getByRole("dialog").getByRole("textbox");
    await field.fill(text);
    await page.getByRole("dialog").getByRole("button", { name: press }).click();
  };
  const ask = async () => {
    await page.getByRole("button", { name: "More", exact: true }).click();
    await page.getByRole("menuitem", { name: "Notes …" }).click();
  };
  await ask();
  await write("Seen in *Porto*.\n\n- twice\n- <b>once</b>");
  await page.locator(".known .own li").first().waitFor();
  assert.deepEqual([await page.locator(".known .own em").textContent(), await page.locator(".known .own b").count()], ["Porto", 0]);
  const file = python("-c", "import sys\nfrom qaudio.vault import Vault\nwith Vault.open(sys.argv[1], read_only=True) as v: print(*v.database.execute('SELECT file_path FROM cx_about').fetchone())", made.root).trim();
  assert.match(readFileSync(join(made.root, file), "utf-8"), /## Notes\n\nSeen in \*Porto\*\.\n\n- twice/);
  // It was changed in the file meanwhile: nothing is written over, and what was written stays in the window.
  await page.locator(".known").getByRole("button", { name: "Change" }).click();
  assert.match(await page.getByRole("dialog").getByRole("textbox").inputValue(), /^Seen in \*Porto\*/);
  const before = readFileSync(join(made.root, file), "utf-8");
  writeFileSync(join(made.root, file), `${before}\nBy hand.\n`);
  await write("From the page");
  await page.getByRole("dialog").getByText("changed meanwhile").waitFor();
  assert.equal(await page.getByRole("dialog").getByRole("textbox").inputValue(), "From the page");
  writeFileSync(join(made.root, file), before);
  await page.getByRole("dialog").getByRole("button", { name: "Save" }).click();
  await page.locator(".known .own", { hasText: "From the page" }).waitFor();
  await page.reload();
  await page.locator(".known .own", { hasText: "From the page" }).waitFor();
  assert.equal(await page.locator("h1").textContent(), name);
  await page.locator(".tile").first().click();
  await ask();
  await write("Their best.");
  await page.locator(".known .own", { hasText: "Their best." }).waitFor();
  await ask();
  await page.getByRole("dialog").getByRole("textbox").waitFor();
  await write("");
  await page.locator(".known").waitFor({ state: "hidden" });
  assert.deepEqual(page.complaints.filter((said) => !said.includes("409")), []);
});

// The sources know two with the name of three artists here, and nothing is asked of the real ones.
const SEVERAL = `
import sys
from pathlib import Path
sys.path[:0] = ["src", "tests"]
from audio_family import sound
from made_up_sources import Artist, MadeUp, link, number
from mutagen.id3 import ID3, TALB, TIT2, TPE1
from qaudio import cli, importer
from qaudio.lookup import asking, found
from qaudio.lookup.wanted import wanted
from qaudio.vault import Vault
root = Path(sys.argv[1])
for at, name in enumerate(["Ada Vale", "Bram Marsh", "Cleo Reis"]):
    path = root.parent / "songs" / f"{name}.mp3"
    sound(path, "mp3", 300 + 50 * at, 2)
    tags = ID3()
    for frame, value in ((TIT2, "Rain"), (TPE1, name), (TALB, f"Rope {at}")):
        tags.add(frame(3, value))
    tags.save(path)
with MadeUp() as sources, Vault.create(root) as vault:
    importer.take_in(vault, root.parent / "songs")
    for at, one in enumerate(wanted(vault), start=1):
        two = [number(1, 10 * at + k) for k in (1, 2)]
        for id in two:
            sources.add(Artist(id, one.name, relations=[link("wikidata", f"https://www.wikidata.org/wiki/Q{at}")]))
        sources.entities[f"Q{at}"] = {"labels": {}, "pages": {"enwiki": one.name}, "claims": {"P18": ["Shot.jpg"]}}
        sources.articles["en", one.name] = "They were <b>a band</b>."
        sources.pictures["Shot.jpg"] = {"Artist": "Ines Lobo", "LicenseShortName": "CC BY-SA 3.0"}
        said = [{"id": two[0], "name": one.name, "albums": ["Rope", "Salt"]}, {"id": two[1], "name": one.name, "about": "a painter", "from": "Porto"}]
        found.write(vault, one, {"state": "check", "candidates": said}, {})
    asking.SOURCES = sources.sources
    vault.close()
    cli.main(["serve", str(root), "--port", "0"])
`;

test("of those of whom the sources know several, one chooses who is meant", async () => {
  const root = join(made.root, "../../Several");
  const service = await serving("-c", SEVERAL, root);
  try {
    const page = await made.open("", { at: service.address });
    const entry = page.locator(".side").getByRole("link", { name: "To check" });
    await entry.waitFor();
    assert.equal(await entry.textContent(), "To check3");
    await entry.click();
    const [one, two, three] = [0, 1, 2].map((k) => page.locator(".which").nth(k));
    const name = await one.getByRole("heading").textContent();
    assert.deepEqual(await one.locator("li p.quiet").allTextContents(), ["Rope, Salt", "a painter · Porto"]);
    assert.match(await one.getByRole("link", { name: "MusicBrainz" }).first().getAttribute("href"), /^https:\/\/musicbrainz\.org\/artist\//);
    await two.getByRole("button", { name: "None of them" }).click();
    await two.getByText("Nothing is looked up about them.").waitFor();
    await one.getByRole("button", { name: /^This one: .*a painter/ }).click();
    await one.getByText("Looking it up …").waitFor();
    await one.getByText("Looking it up …").waitFor({ state: "detached" });
    assert.match(await one.textContent(), /Found\. It is on the page\./);
    assert.equal(await entry.textContent(), "To check1");
    await one.getByRole("heading").getByRole("link").click();
    await page.locator(".known .text", { hasText: "They were <b>a band</b>." }).waitFor();
    assert.equal(await page.locator("header.about img").evaluate((image) => image.decode().then(() => image.naturalWidth > 0)), true);
    await page.goBack();
    await one.getByText("Found. It is on the page.").waitFor(); // (as it was left)
    const names = readFileSync(join(root, ".qaudio/names.yaml"), "utf-8");
    assert.ok(names.includes(`${name}: https://musicbrainz.org/artist/`));
    // Somebody answered with the command meanwhile.
    writeFileSync(join(root, ".qaudio/names.yaml"), names.replace("leave:", `leave:\n- ${await three.getByRole("heading").textContent()}`));
    await three.getByRole("button", { name: "None of them" }).click();
    await three.getByText("does not wait for an answer any more").waitFor();
    await page.reload();
    await page.locator(".which, .nothing p").first().waitFor();
    assert.equal(await page.getByText("There is nobody to choose here.").count(), 1);
    assert.deepEqual(page.complaints.filter((said) => !said.includes("409")), []);
  } finally {
    await service.stop();
  }
});

test("each vault of a library keeps its own, and an episode's place", async () => {
  const both = await library({ recordings: 60, episodes: 20, shows: 2, long: 40 });
  const service = await serve(both.root);
  try {
    const page = await both.open("", { at: service.address });
    await page.waitForFunction(() => qaudio.page.stores.every((store) => store.whole));
    await page.locator(".middle").click({ position: { x: 2, y: 2 } });
    await page.evaluate(() => {
      const [music, radio] = qaudio.page.stores;
      qaudio.page.give(music, [1], 5);
      radio.lists.make("To hear", { rows: [3] });
      qaudio.page.play(radio, [3]);
    });
    await page.waitForFunction(() => qaudio.page.player.ready);
    await page.evaluate(() => qaudio.page.player.seek(25));
    await page.waitForFunction(() => qaudio.page.player.time > 25.2);
    await page.evaluate(() => qaudio.page.player.pause());
    await page.waitForTimeout(100);
    await page.close({ runBeforeUnload: true });
    const other = await both.open("", { at: service.address }); // another browser, which remembers nothing
    await other.waitForFunction(() => qaudio.page.stores.every((store) => store.whole));
    const said = await other.evaluate(() => qaudio.page.stores.map((store) => [store.stars[1], store.lists.all.map(({ title }) => title), store.place[3]]));
    assert.deepEqual(said, [[5, [], 0], [0, ["To hear"], 25]]);
    const alone = await both.open("", { at: `${service.address}Music/` });
    assert.equal(await alone.evaluate(() => qaudio.page.store.stars[1]), 5);
    assert.deepEqual([page.complaints, other.complaints, alone.complaints], [[], [], []]);
  } finally {
    await service.stop();
    await both.close();
  }
});
