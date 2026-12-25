// What the service adds: what one does is kept in the vault, and nothing of it is lost while the service is away.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { library, serve, vault } from "./open.mjs";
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
