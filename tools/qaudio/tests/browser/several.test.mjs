// Several vaults in one player: each with its own views, search and queue.
import assert from "node:assert/strict";
import { existsSync, renameSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { after, afterEach, before, test } from "node:test";
import { library } from "./open.mjs";

let made;
before(async () => (made = await library()));
after(() => made?.close());
afterEach(() => made?.tidy());

const side = (page) => page.getByRole("navigation", { name: "The vaults" });
const heading = (page, name) => page.getByRole("heading", { level: 1, name, exact: true });
const playing = (page) => page.evaluate(() => { const { page } = qaudio; return { title: page.current?.store.title(page.current.row), vault: page.now.folder, sounds: page.player.playing, time: page.player.time }; });
const goesOn = (page) => page.waitForFunction(() => qaudio.page.player.playing && qaudio.page.player.time > 0.2);
const twice = (page, line) => page.locator(".list .song[id]").nth(line).locator(".length").dblclick();
const menu = async (page, line, name) => {
  await page.locator(".list .song[id]").nth(line).locator(".length").click({ button: "right" });
  await page.getByRole("menuitem", { name, exact: true }).click();
};

test("the vaults beside each other", async () => {
  const page = await made.open();
  await heading(page, "Audio").waitFor();
  for (const [name, what] of [["Music", "600 songs"], ["Radio", "4 shows · 120 episodes"]]) {
    const head = page.locator("h2.whole", { hasText: name });
    await head.filter({ hasText: what }).waitFor();
  }
  await page.waitForFunction(() => qaudio.page.stores.every(({ whole }) => whole));
  assert.deepEqual(await side(page).locator(".entry:visible .text").allTextContents(), ["All vaults", "Music", "Radio"]);
  await side(page).getByRole("link", { name: "Radio" }).click();
  await heading(page, "Radio").waitFor();
  assert.equal(new URL(page.url()).hash, "#vault=Radio");
  assert.deepEqual(await side(page).locator(".entry:visible .text").allTextContents(), ["All vaults", "Music", "Radio", "Shows", "Years", "Episodes", "Stations", "Playlists"]);
  await side(page).getByRole("link", { name: "Shows" }).click();
  await heading(page, "Shows").waitFor();
  assert.equal(await side(page).locator("[aria-current] .text").textContent(), "Shows");
  const show = await page.locator(".tile .name").first().textContent();
  await page.locator(".tile").first().click();
  await heading(page, show).waitFor();
  assert.match(page.url(), /#vault=Radio&show=/);
  await side(page).getByRole("link", { name: "Music" }).click();
  await heading(page, "Music").waitFor();
  assert.ok((await side(page).locator(".entry:visible .text").allTextContents()).includes("Artists"));
  assert.deepEqual(page.complaints, []);
});

test("only the vault that is looked at is read", async () => {
  const page = await made.open("#vault=Radio&view=shows");
  await heading(page, "Shows").waitFor();
  assert.deepEqual(await page.evaluate(() => qaudio.page.stores.map((store) => Boolean(store.opening))), [false, true]);
  await page.goto(`${made.address}#vault=Talks`);
  await page.getByText("There is no vault “Talks” here.").waitFor();
  assert.deepEqual(page.complaints, []);
});

test("going from one to the other does not stop the sound, and each keeps its queue", async () => {
  const page = await made.open("#vault=Music&view=songs");
  await page.evaluate(() => qaudio.page.setVolume(0));
  const long = await page.evaluate(() => qaudio.page.store.order.findIndex((row) => qaudio.page.store.length[row] > 10));
  await page.evaluate((at) => qaudio.page.play(qaudio.page.store, qaudio.page.store.order, at), long);
  await goesOn(page);
  const song = await playing(page);
  await side(page).getByRole("link", { name: "Radio" }).click();
  await side(page).getByRole("link", { name: "Episodes" }).click();
  await heading(page, "Episodes").waitFor();
  const still = await playing(page);
  assert.deepEqual([still.title, still.vault, still.sounds], [song.title, "Music", true]);
  assert.ok(still.time > song.time);
  assert.match(await page.locator(".player .name a").getAttribute("href"), /^#vault=Music&recording=/);

  // What is added from here waits in the queue of this vault.
  await menu(page, 4, "Play last");
  await page.getByText(/^“.+” in the queue of Radio$/).waitFor();
  assert.equal((await playing(page)).title, song.title);
  assert.deepEqual(await page.evaluate(() => qaudio.page.stores.map(({ queue }) => queue.size)), [600, 1]);

  // Played from here, the music stays where it was.
  await twice(page, 0);
  await page.waitForFunction(() => qaudio.page.now.folder === "Radio" && qaudio.page.player.playing);
  assert.deepEqual(await page.evaluate(() => qaudio.page.stores.map(({ queue }) => queue.size)), [600, 120]);
  await page.keyboard.press("Shift+ArrowRight");
  assert.equal((await playing(page)).vault, "Radio");
  await page.getByRole("button", { name: "Queue", exact: true }).click();
  const whose = page.getByRole("group", { name: "Whose queue" });
  assert.deepEqual(await whose.getByRole("button").allTextContents(), ["Music", "Radio"]);
  assert.equal(await whose.locator("[aria-pressed=true]").textContent(), "Radio");
  await whose.getByRole("button", { name: "Music" }).click();
  assert.equal((await playing(page)).vault, "Radio"); // (it was only looked at)
  assert.equal(await page.locator(".entry-line.playing .name").textContent(), song.title);
  await page.locator(".entry-line.playing").click();
  await page.waitForFunction(() => qaudio.page.now.folder === "Music" && qaudio.page.player.playing);
  const again = await playing(page);
  assert.equal(again.title, song.title);

  // All of it is there again the next time.
  await page.reload();
  await page.waitForFunction(() => qaudio.page?.stores.every(({ whole }) => whole));
  assert.deepEqual(await page.evaluate(() => [qaudio.page.now.folder, ...qaudio.page.stores.map(({ queue }) => queue.size)]), ["Music", 600, 120]);
  assert.equal(await page.locator(".player .name").textContent(), song.title);
  assert.deepEqual(page.complaints, []);
});

test("music goes on where it was, after something else was heard", async () => {
  const page = await made.open("#vault=Music");
  await page.evaluate(() => {
    const { page } = qaudio;
    page.setVolume(0);
    page.play(page.store, page.store.order, page.store.order.findIndex((row) => page.store.length[row] > 10));
  });
  await goesOn(page);
  await page.evaluate(() => qaudio.page.player.seek(12));
  await page.waitForFunction(() => qaudio.page.player.time > 12.2);
  await page.goto(`${made.address}#vault=Radio&view=episodes`);
  await page.locator(".list .song[id]").first().waitFor();
  await twice(page, 2);
  await page.waitForFunction(() => qaudio.page.now.folder === "Radio" && qaudio.page.player.time > 0.2);
  await page.evaluate(() => { const [music] = qaudio.page.stores; qaudio.page.playQueued(music, music.queue.at); });
  await page.waitForFunction(() => qaudio.page.now.folder === "Music" && qaudio.page.player.playing);
  const { time } = await playing(page);
  assert.ok(time >= 12 && time < 16, `at ${time}`);
  assert.deepEqual(page.complaints, []);
});

test("a search in one vault, or in all", async () => {
  const page = await made.open("#vault=Radio");
  const box = page.getByRole("combobox");
  assert.equal(await box.getAttribute("placeholder"), "Search Radio");
  const word = await page.evaluate(async () => {
    const { page } = qaudio;
    await page.openAll(page.stores);
    const [music, radio] = page.stores;
    const some = (store) => new Set([...store.order].flatMap((row) => store.title(row).split(" ")));
    const there = some(radio);
    return [...some(music)].find((one) => one.length > 4 && there.has(one));
  });
  const many = (at) => page.evaluate(([at, word]) => { const { stores } = qaudio.page; return stores[at].search.find(qaudio.query.parse(word)).length; }, [at, word]);
  await box.fill(word);
  await page.getByRole("option", { name: `Everything with “${word}”`, exact: true }).click();
  await heading(page, `“${word}”`).waitFor();
  assert.match(page.url(), /#vault=Radio&q=/);
  assert.equal(await page.locator(".list .song[id]").count(), await many(1));

  // From there to all of them, and into one of these.
  await page.getByRole("link", { name: "In all vaults" }).click();
  await page.locator("h2.whole", { hasText: "Music" }).waitFor();
  assert.equal(new URL(page.url()).hash, `#q=${word}`);
  assert.equal(await box.getAttribute("aria-label"), "Search all vaults");
  for (const [at, name, what] of [[0, "Music", "songs"], [1, "Radio", "episodes"]]) await page.locator("h2.whole", { hasText: name }).filter({ hasText: `${await many(at)} ${what}` }).waitFor();
  await page.evaluate(() => qaudio.page.setVolume(0));
  const music = page.getByRole("grid", { name: "Music" });
  const title = await music.locator(".song[id] .title .name").nth(1).textContent();
  await music.locator(".song[id] .length").nth(1).dblclick();
  await page.waitForFunction(() => qaudio.page.player.playing);
  assert.deepEqual([(await playing(page)).title, await page.evaluate(() => qaudio.page.queue.size)], [title, await many(0)]); // all that was found, not only what is shown
  await page.getByRole("link", { name: "All of it in Radio" }).click();
  await page.waitForFunction(() => qaudio.page.store?.folder === "Radio");
  assert.match(page.url(), /#vault=Radio&q=/);

  // While writing, in all of them: who is found is said with their vault.
  await page.goto(made.address);
  const show = await page.evaluate(() => { const [, radio] = qaudio.page.stores; return radio.names.name[radio.centred()[0]]; });
  await box.fill(show);
  const option = page.getByRole("option", { name: new RegExp(`^(show)?\\s*${show}\\s*Radio$`, "i") });
  await option.click();
  await heading(page, show).waitFor();
  assert.match(page.url(), /#vault=Radio&show=/);
  await box.fill("xyzzy");
  await page.getByRole("option", { name: "Everything in all vaults with “xyzzy”" }).click();
  await page.getByText("Nothing was found.").waitFor();
  assert.equal(new URL(page.url()).hash, "#q=xyzzy");
  assert.deepEqual(page.complaints, []);
});

test("a vault that is taken out of the library", async () => {
  const [there, away] = [join(made.root, "Radio"), `${made.root} away`];
  renameSync(there, away);
  try {
    const page = await made.open();
    await page.getByText("“Radio” is not here any more.").waitFor();
    assert.deepEqual(await side(page).locator(".entry:visible .text").allTextContents(), ["All vaults", "Music"]);
    const own = await made.browser.newPage();
    await own.goto(pathToFileURL(join(away, "index.html")).href);
    await own.waitForFunction(() => window.qaudio?.page?.store?.whole);
    assert.equal(await own.getByRole("heading", { level: 1 }).textContent(), "Radio");
    assert.ok(existsSync(join(made.root, "Music", "index.html")));
  } finally {
    renameSync(away, there);
  }
});
