// What the service adds: what one does is kept in the vault, and nothing of it is lost while the service is away.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { library, serve, shows, vault } from "./open.mjs";
import { python } from "../page/load.mjs";

let made;
let served;
before(async () => {
  made = await vault({ videos: 300 });
  served = await serve(made.root);
});
after(async () => {
  await served?.stop();
  await made?.close();
});
afterEach(() => made?.tidy());

const open = (hash = "", about = {}) => made.open(hash, { at: served.address, ...about });
/** Until everything is sent. */
const sent = (page) => page.waitForFunction(() => qvideo.page.stores.every(({ service }) => !service.sending && !service.waits && service.timer === undefined));
const answer = async (page, name, press) => {
  const dialog = page.getByRole("dialog");
  if (name !== undefined) await dialog.getByLabel("Name").fill(name);
  await dialog.getByRole("button", { name: press }).click();
  await dialog.waitFor({ state: "detached" });
};
const playlists = () => (existsSync(join(made.root, "Playlists")) ? readdirSync(join(made.root, "Playlists")).sort() : []);
const tracks = (name) => JSON.parse(readFileSync(join(made.root, "Playlists", name), "utf-8")).playlist.track.map(({ title }) => title);
const row = (page, k) => page.evaluate((k) => qvideo.page.store.order[k], k);
const menu = (page, name) => page.getByRole("menuitem", { name, exact: true }).click();
const whole = (page) => page.waitForFunction(() => window.qvideo?.page?.store?.whole);
const titles = (page) => page.evaluate(() => [...qvideo.page.store.lists.rows(qvideo.page.store.lists.named(qvideo.page.state.playlist))].map((row) => qvideo.page.store.title(row)));

test("the page is as from the folder, and nothing in it is refused", async () => {
  const page = await open();
  assert.equal(await page.evaluate(() => qvideo.served), "changes");
  await page.locator(".clip a").first().click();
  await page.waitForFunction(() => qvideo.page.player.time > 0.2);
  await page.evaluate(() => document.fonts.ready);
  assert.deepEqual(page.complaints, []);
});

test("a playlist is made, filled, put in order, named and removed, all in its file", async () => {
  const page = await open("#view=videos");
  const first = await page.evaluate(() => [0, 1, 2].map((k) => qvideo.page.store.title(qvideo.page.store.order[k])));
  await page.locator(".clip a").first().click({ button: "right" });
  await menu(page, "Add to a playlist …");
  await menu(page, "New playlist …");
  await answer(page, "On the road", "Save");
  await page.getByText("“On the road” is a playlist now.").waitFor();
  await sent(page);
  await page.evaluate(() => qvideo.page.store.lists.add(qvideo.page.store.lists.named("On the road"), [1, 2].map((k) => qvideo.page.store.order[k])));
  await sent(page);
  assert.deepEqual([playlists(), tracks("On the road.json")], [["On the road.json"], first]);
  await page.locator(".side").getByRole("link", { name: "On the road" }).click();
  await page.locator(".lines .entry-line").first().waitFor();
  await page.getByRole("listbox", { name: "On the road" }).focus();
  await page.keyboard.press("Home");
  await page.keyboard.press("Alt+ArrowDown");
  await sent(page);
  assert.deepEqual(tracks("On the road.json"), [first[1], first[0], first[2]]);
  assert.deepEqual(await titles(page), [first[1], first[0], first[2]]);
  assert.equal(await page.getByText("In this browser only").count(), 0);
  await page.keyboard.press("Delete");
  await sent(page);
  assert.deepEqual(tracks("On the road.json"), [first[1], first[2]]);
  await page.getByRole("button", { name: "More", exact: true }).click();
  await menu(page, "Name and note …");
  await page.getByRole("dialog").getByLabel("Note").fill("Two\nlines");
  await answer(page, "Going home", "Save");
  await shows(page, "Going home");
  await sent(page);
  assert.deepEqual(playlists(), ["Going home.json"]);
  assert.deepEqual(await page.evaluate(() => [qvideo.page.store.lists.own.length, localStorage.getItem(`qvideo lists ${qvideo.page.store.said.vault}`)]), [0, "[]"]);
  await page.reload();
  await shows(page, "Going home");
  await whole(page);
  assert.deepEqual(await titles(page), [first[1], first[2]]);
  assert.equal(await page.getByText("Two lines").count(), 1);
  await page.getByRole("button", { name: "More", exact: true }).click();
  await menu(page, "Delete …");
  await answer(page, undefined, "Delete");
  await shows(page, "Playlists");
  await sent(page);
  assert.deepEqual(playlists(), []);
  assert.deepEqual(page.complaints, []);
});

test("many changes at once end as they are seen", async () => {
  const page = await open("#view=playlists");
  const seen = await page.evaluate(() => {
    const { store } = qvideo.page;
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
  const write = (track) => writeFileSync(join(made.root, "Playlists/By hand.json"), JSON.stringify({ playlist: { title: "By hand", track } }));
  const [one, other] = await page.evaluate(() => [0, 1].map((row) => ({ title: qvideo.page.store.title(row), creator: qvideo.page.store.names.name[qvideo.page.store.who(row, "artist")[0]] })));
  write([one]);
  await back();
  await page.locator(".side").getByRole("link", { name: "By hand" }).click();
  await page.locator(".lines .entry-line").first().waitFor();
  write([other, other]);
  await page.evaluate(() => qvideo.page.store.lists.add(qvideo.page.store.lists.named("By hand"), [5]));
  await page.getByText("was changed in its file meanwhile").waitFor();
  await sent(page);
  assert.deepEqual(tracks("By hand.json"), [other.title, other.title]);
  assert.deepEqual(await titles(page), [other.title, other.title]);
  assert.deepEqual(page.complaints, []);
});

test("stars are given in the menu, with the keys, and for what plays", async () => {
  const page = await open("#view=videos");
  const five = () => page.evaluate(() => qvideo.page.store.stars.filter((many) => many === 5).length);
  const [before, one] = [await five(), await row(page, 0)];
  const stars = () => page.evaluate((row) => qvideo.page.store.stars[row], one);
  await page.evaluate((row) => qvideo.page.store.stars[row] === 5 && qvideo.page.give(qvideo.page.store, [row], 0), one);
  await page.locator(".clip a").first().click({ button: "right" });
  await menu(page, "Stars …");
  await page.getByRole("menuitemradio", { name: "★★★★★", exact: true }).click();
  assert.equal(await stars(), 5);
  await page.locator(".clip a").first().click();
  await page.waitForFunction(() => qvideo.page.player.ready);
  await page.keyboard.press("3");
  assert.equal(await stars(), 3);
  await page.getByRole("group", { name: "Stars" }).getByRole("button", { name: "5 stars" }).click();
  await sent(page);
  await page.goto(`${served.address}?again#q=stars:5`);
  await whole(page);
  const found = await page.evaluate(() => qvideo.page.store.search.find(qvideo.query.parse("stars:5")).length);
  assert.equal(await stars(), 5);
  assert.deepEqual([await five(), found - before <= 1], [found, true]);
  assert.deepEqual(page.complaints, []);
});

test("what is watched is written down, with its time", async () => {
  const page = await open("#view=videos");
  await page.locator(".clip a").nth(1).click();
  await page.waitForFunction(() => qvideo.page.counted); // (after two of its four seconds)
  await sent(page);
  const year = String(new Date().getUTCFullYear());
  const lines = readFileSync(join(made.root, `.qvideo/plays/${year}.jsonl`), "utf-8").trim().split("\n");
  const last = JSON.parse(lines.at(-1));
  const [mark, plays] = await page.evaluate(() => [qvideo.page.store.mark(qvideo.page.current.row), qvideo.page.store.plays[qvideo.page.current.row]]);
  assert.ok(last.film.startsWith(mark) && Math.abs(Date.now() - Date.parse(last.played)) < 10000);
  await page.reload();
  await whole(page);
  assert.equal(await page.evaluate((mark) => qvideo.page.store.plays[qvideo.page.store.findAll([mark])[0]], mark), plays);
  assert.deepEqual(page.complaints, []);
});

test("while the service is away, or an import runs, nothing is lost", async () => {
  const page = await open("#view=videos");
  const port = served.port;
  await served.stop();
  await page.evaluate(() => {
    const { store } = qvideo.page;
    qvideo.page.give(store, [20], 4);
    store.lists.make("While away", { rows: [20, 21] });
    store.service.played(store.mark(20));
  });
  await page.getByText("qvideo serve does not answer").waitFor();
  served = await serve(made.root, "--port", port);
  assert.equal(served.port, port);
  await sent(page);
  assert.ok(playlists().includes("While away.json"));
  // An import holds the vault. The page is closed meanwhile, and opened again.
  const holds = python("-c", "import sys\nfrom qvideo.vault import Vault\nwith Vault.open(sys.argv[1]) as v: print(v.database.execute('SELECT stars FROM cx_listening WHERE stars = 4').fetchall())", made.root);
  assert.match(holds, /4\.0/);
  await page.route("**/changes", (route) => route.fulfill({ status: 503, contentType: "application/json", body: '{"wrong": "qvideo is working on this vault."}' }));
  await page.evaluate(() => qvideo.page.give(qvideo.page.store, [30], 1));
  await page.waitForFunction(() => qvideo.page.store.service.failures > 0);
  await page.reload();
  await whole(page);
  assert.equal(await page.evaluate(() => qvideo.page.store.stars[30]), 1, "the browser remembers it");
  await page.unroute("**/changes");
  await sent(page);
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await whole(page);
  assert.equal(await page.evaluate(() => qvideo.page.store.stars[30]), 1, "and the vault has it");
});

/** Every opener the system could have, put in front of them all: it writes down what it is given. */
function player(folder) {
  mkdirSync(folder, { recursive: true });
  for (const name of ["open", "xdg-open"]) writeFileSync(join(folder, name), `#!/bin/sh\nprintf '%s\\n' "$1" >> "${folder}/told"\n`, { mode: 0o755 });
  return { told: () => (existsSync(join(folder, "told")) ? readFileSync(join(folder, "told"), "utf-8").trim().split("\n") : []), path: `${folder}:${process.env.PATH}` };
}

test("read-only, it is as from the folder; and a video opens in this computer's player", async () => {
  const its = player(join(made.root, "../../player"));
  const before = process.env.PATH;
  process.env.PATH = its.path;
  const service = await serve(made.root, "--read-only");
  process.env.PATH = before;
  try {
    const page = await made.open("#view=videos", { at: service.address });
    assert.equal(await page.evaluate(() => qvideo.page.store.service), null);
    const clip = page.locator(".clip a").first();
    await clip.click({ button: "right" });
    assert.equal(await page.getByRole("menuitem", { name: "Stars …" }).count(), 0);
    await menu(page, "Open in this computer's player");
    await page.getByText("opens in this computer's player").waitFor();
    const path = await page.evaluate(() => qvideo.page.store.path(qvideo.page.store.order[0]));
    assert.deepEqual(its.told().map((one) => one.endsWith(path)), [true]);
    // One that no browser plays has the button where its picture would be.
    await page.evaluate(() => (qvideo.page.store.browser[qvideo.page.store.order[1]] = 0));
    await page.route("**/*.mp4", (route) => route.fulfill({ status: 200, contentType: "video/mp4", body: "no video" }));
    await page.locator(".clip a").nth(1).click();
    await page.getByRole("button", { name: "Open in this computer's player" }).click();
    await page.waitForFunction(() => document.querySelectorAll(".notes p").length > 1);
    assert.equal(its.told().length, 2);
    assert.deepEqual(page.complaints, []);
  } finally {
    await service.stop();
  }
});

const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEklEQVR4nGP4z8CAFWEXHbQSACj/P8Fu7N9hAAAAAElFTkSuQmCC", "base64");

test("an artist gets a picture, chosen or dropped, and it is in the vault", async () => {
  const page = await open("#view=artists");
  await page.locator(".tile").nth(2).click();
  await page.locator("header.about").waitFor();
  const name = await page.locator("h1").textContent();
  const choose = async (button, content) => {
    const [chooser] = await Promise.all([page.waitForEvent("filechooser"), page.locator("header.about .give").click({ force: true })]);
    await chooser.setFiles({ name: "x.png", mimeType: "image/png", buffer: content });
  };
  const shown = () => page.locator("header.about img.portrait").evaluate((image) => image.decode().then(() => image.src));
  await choose("Add a picture", Buffer.from("no picture"));
  await page.getByText("cannot be read as a picture").waitFor();
  await choose("Add a picture", PNG);
  await page.getByText(`“${name}” has a new picture.`).waitFor();
  const first = await shown();
  // Another is dropped onto them; it only takes the place of the first when that is meant.
  const other = Buffer.from(python("-c", "import base64, io\nfrom PIL import Image\nout = io.BytesIO()\nImage.new('RGB', (40, 30), 'teal').save(out, 'JPEG')\nprint(base64.b64encode(out.getvalue()).decode())"), "base64");
  const held = await page.evaluateHandle((data) => {
    const all = new DataTransfer();
    all.items.add(new File([Uint8Array.from(atob(data), (one) => one.charCodeAt(0))], "y.jpg", { type: "image/jpeg" }));
    return all;
  }, other.toString("base64"));
  for (const what of ["dragover", "drop"]) await page.locator("header.about .giving").dispatchEvent(what, { dataTransfer: held });
  await page.getByRole("dialog").getByRole("button", { name: "Replace it" }).click();
  await page.getByRole("dialog").waitFor({ state: "detached" });
  await page.waitForFunction((first) => document.querySelector("header.about img.portrait")?.src !== first, first);
  await page.reload();
  await page.locator("header.about").waitFor();
  assert.notEqual(await shown(), first);
  assert.deepEqual(page.complaints.filter((said) => !said.includes("409")), []);
});

test("each vault of a library keeps its own; tags are answered, and a place in a long video", async () => {
  const both = await library({ videos: 200, long: 4 });
  const service = await serve(both.root);
  try {
    const page = await both.open("#vault=Home%20Videos&view=questions", { at: service.address });
    await page.evaluate(() => qvideo.page.openAll(qvideo.page.stores));
    const group = page.locator(".answers");
    const names = await page.locator(".tiles .tile .name").allTextContents();
    assert.ok(names.length > 3, names.join());
    const kinds = () => page.evaluate((names) => {
      const { store } = qvideo.page;
      return names.map((name) => [store.tags.kind[store.tagNamed(name)], store.tagNamed(name) >= 0 && store.tags.name[store.tagNamed(name)]]);
    }, names.slice(0, 4));
    const many = () => page.evaluate((name) => qvideo.page.store.withTag.of(qvideo.page.store.tagNamed(name)).length, names[0]);
    const alone = await many();
    await page.getByRole("button", { name: `${names[0]} is a person`, exact: true }).click();
    await page.getByRole("button", { name: `${names[1]} is something else`, exact: true }).click();
    await page.getByRole("button", { name: `More answers about ${names[2]}`, exact: true }).click();
    await menu(page, "The same as …");
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Who, or what").fill("Nobody at all");
    await dialog.getByRole("button", { name: "It is the same" }).click();
    await dialog.getByText("Nobody and nothing here is called “Nobody at all”.").waitFor();
    await dialog.getByLabel("Who, or what").fill(names[0].toLowerCase());
    await dialog.getByRole("button", { name: "It is the same" }).click();
    await dialog.waitFor({ state: "detached" });
    await page.getByRole("button", { name: `More answers about ${names[3]}`, exact: true }).click();
    await menu(page, "No tag, only a remark");
    const wanted = [[1, names[0]], [2, names[1]], [1, names[0]], [undefined, false]];
    assert.deepEqual(await kinds(), wanted);
    assert.ok((await many()) > alone);
    assert.equal((await page.locator(".tiles .tile .name").allTextContents()).some((name) => names.slice(0, 4).includes(name)), false);
    // It is found, and said, by its new name.
    const found = await page.evaluate((name) => qvideo.page.store.search.find([qvideo.query.pair("tag", name)]).length, names[2]);
    assert.equal(found, await many());
    await page.evaluate(() => {
      const [home, music] = qvideo.page.stores;
      qvideo.page.give(music, [1], 5);
      home.lists.make("To watch", { rows: [3] });
      home.stay(7, 700, qvideo.minutes());
      home.service.place(home.mark(7), 700);
    });
    await page.waitForTimeout(100);
    await page.close({ runBeforeUnload: true });
    const other = await both.open("#vault=Home%20Videos", { at: service.address }); // another browser, which remembers nothing
    await other.evaluate(() => qvideo.page.openAll(qvideo.page.stores));
    const said = await other.evaluate(() => qvideo.page.stores.map((store) => [store.stars[1] === 5, store.lists.all.map(({ title }) => title), store.place[7]]));
    assert.deepEqual(said, [[false, ["To watch"], 700], [true, [], 0]]);
    assert.deepEqual(await other.evaluate((names) => names.map((name) => [qvideo.page.store.tags.kind[qvideo.page.store.tagNamed(name)], qvideo.page.store.tagNamed(name) >= 0 && qvideo.page.store.tags.name[qvideo.page.store.tagNamed(name)]]), names.slice(0, 4)), wanted);
    // What was said wrong can be said anew, on its own page.
    await other.goto(`${service.address}#vault=Home%20Videos&subject=${encodeURIComponent(names[1])}`);
    await shows(other, names[1]);
    await other.getByRole("button", { name: "Not a subject, or another name …" }).click();
    await other.getByRole("menuitemradio", { name: "A person" }).click();
    await other.locator("header.about p.quiet", { hasText: /^Person$/ }).waitFor();
    await other.waitForFunction(() => qvideo.page.stores.every(({ service }) => !service.waits && !service.sending));
    const alone2 = await both.open("", { at: `${service.address}Music%20Videos/` });
    assert.equal(await alone2.evaluate(() => qvideo.page.store.stars[1]), 5);
    assert.deepEqual([page.complaints, other.complaints, alone2.complaints], [[], [], []]);
  } finally {
    await service.stop();
    await both.close();
  }
});
