// Several vaults in one player: each with its own views, search and queue, and the page above them.
import assert from "node:assert/strict";
import { existsSync, renameSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { after, afterEach, before, test } from "node:test";
import { library, shows } from "./open.mjs";

let made;
before(async () => (made = await library({ videos: 300, long: 12 })));
after(() => made?.close());
afterEach(() => made?.tidy());

const side = (page) => page.getByRole("navigation", { name: "The vaults" });
const entries = (page) => side(page).locator(".entry:visible .text").allTextContents();
const playing = (page) => page.evaluate(() => { const { page } = qvideo; return { title: page.current?.store.title(page.current.row), vault: page.now.folder, plays: page.player.playing, time: page.player.time }; });
const goesOn = (page) => page.waitForFunction(() => qvideo.page.player.playing && qvideo.page.player.time > 0.2);
const sizes = (page) => page.evaluate(() => Object.fromEntries(qvideo.page.stores.map(({ folder, queue }) => [folder, queue.size])));
const whole = (page) => page.waitForFunction(() => qvideo.page?.stores.every(({ whole }) => whole));
const menu = async (page, k, name) => {
  await page.locator(".grid .clip").nth(k).click({ button: "right" });
  await page.getByRole("menuitem", { name, exact: true }).click();
};

test("the vaults beside each other", async () => {
  const page = await made.open();
  await shows(page, "Video");
  await whole(page);
  for (const [name, what] of [["Home Videos", "300 videos"], ["Music Videos", "artists · 300 videos"]]) await page.locator("h2.whole", { hasText: name }).filter({ hasText: what }).waitFor();
  assert.deepEqual(await entries(page), ["All vaults", "Home Videos", "Music Videos"]);
  assert.equal(await side(page).locator("[aria-current]").textContent(), "All vaults");
  await side(page).getByRole("link", { name: "Home Videos" }).click();
  await shows(page, "Home Videos");
  assert.equal(new URL(page.url()).hash, "#vault=Home+Videos");
  assert.deepEqual((await entries(page)).slice(0, 6), ["All vaults", "Home Videos", "Years", "Videos", "People", "Subjects"]);
  await side(page).getByRole("link", { name: /^People/ }).click();
  await shows(page, "People");
  assert.equal(await side(page).locator("[aria-current] .text").textContent(), "People");
  await page.locator(".tile").first().click();
  assert.match(page.url(), /#vault=Home\+Videos&person=/);
  await side(page).getByRole("link", { name: "Music Videos" }).click();
  await shows(page, "Music Videos");
  assert.ok((await entries(page)).includes("Artists") && !(await entries(page)).includes("People"));
  assert.deepEqual(page.complaints, []);
});

test("only the vault that is looked at is read", async () => {
  const page = await made.open("#vault=Home+Videos&view=years");
  await shows(page, "Years");
  assert.deepEqual(await page.evaluate(() => qvideo.page.stores.map((store) => [store.folder, Boolean(store.opening)])), [["Home Videos", true], ["Music Videos", false]]);
  await page.goto(`${made.address}#vault=Lectures`);
  await page.getByText("There is no vault “Lectures” here.").waitFor();
  await page.getByRole("link", { name: "All vaults" }).last().click();
  await shows(page, "Video");
  assert.deepEqual(page.complaints, []);
});

test("what is watched goes on beside the other vault, and each keeps its queue", async () => {
  const page = await made.open("#vault=Music+Videos&view=videos");
  await page.evaluate(() => { const { page } = qvideo; page.setVolume(0); page.play(page.store, page.store.order, 0); });
  await goesOn(page);
  const music = await playing(page);
  assert.equal(music.vault, "Music Videos");
  await side(page).getByRole("link", { name: "Home Videos" }).click();
  await shows(page, "Home Videos");
  await side(page).getByRole("link", { name: /^Videos/ }).click();
  await page.waitForFunction(() => qvideo.page.store.folder === "Home Videos" && qvideo.page.player.playing);
  assert.equal((await playing(page)).title, music.title); // (small, in the corner)

  // What is added from here waits in the queue of this vault.
  await menu(page, 3, "Play last");
  await page.getByText(/^“.+” in the queue of Home Videos$/).waitFor();
  assert.deepEqual(await sizes(page), { "Home Videos": 1, "Music Videos": 300 });
  assert.equal((await playing(page)).title, music.title);

  // Played or shuffled from here, only what is from here comes, and the music stays where it was.
  const [year, many] = await page.evaluate(() => qvideo.page.store.said.years.reduce((one, other) => (other[1] > one[1] ? other : one)));
  await page.goto(`${made.address}#vault=Home+Videos&year=${year}`);
  await shows(page, String(year));
  await page.getByRole("button", { name: "Shuffle", exact: true }).click();
  await page.waitForFunction(() => qvideo.page.now.folder === "Home Videos" && qvideo.page.player.playing);
  assert.deepEqual(await sizes(page), { "Home Videos": many, "Music Videos": 300 });
  const years = await page.evaluate(() => { const [{ queue, date }] = qvideo.page.stores; return [...new Set(queue.entries.map(({ item }) => Math.floor(date[item] / 10000)))]; });
  assert.deepEqual(years, [year]);
  await page.evaluate(() => qvideo.page.next());
  assert.equal((await playing(page)).vault, "Home Videos");
  await page.evaluate(() => qvideo.page.toggleQueue(true));
  const whose = page.getByRole("group", { name: "Whose queue" });
  assert.deepEqual(await whose.getByRole("button").allTextContents(), ["Home Videos", "Music Videos"]);
  assert.equal(await whose.locator("[aria-pressed=true]").textContent(), "Home Videos");
  await whose.getByRole("button", { name: "Music Videos" }).click();
  assert.equal((await playing(page)).vault, "Home Videos"); // (it was only looked at)
  await page.locator(".entry-line.playing").click();
  await page.waitForFunction(() => qvideo.page.now.folder === "Music Videos" && qvideo.page.player.playing);
  assert.equal((await playing(page)).title, music.title);

  // All of it is there again the next time.
  await page.goto(`${made.address}#vault=Music+Videos`);
  await page.waitForTimeout(400); // (a queue is written soon, not at once)
  await page.reload();
  await page.waitForFunction(() => qvideo.page?.now.whole);
  assert.equal(await page.evaluate(() => qvideo.page.now.folder), "Music Videos");
  await page.evaluate(() => qvideo.page.openAll(qvideo.page.stores));
  assert.deepEqual(await sizes(page), { "Home Videos": many, "Music Videos": 300 });
  assert.deepEqual(page.complaints, []);
});

test("a video is let go only on a playlist of its own vault", async () => {
  const page = await made.open("#vault=Home+Videos&view=videos");
  await page.evaluate(async () => {
    await qvideo.page.openAll(qvideo.page.stores);
    for (const store of qvideo.page.stores) store.lists.make(`Of ${store.folder}`, { rows: [] });
  });
  assert.deepEqual(await side(page).locator(".lists .text:visible").allTextContents(), ["Of Home Videos"]);
  await page.locator(".grid .clip").first().hover();
  await page.mouse.down();
  await page.mouse.move(300, 300, { steps: 5 });
  assert.deepEqual(await side(page).locator(".lists .text:visible").allTextContents(), ["Of Home Videos", "New playlist …"]);
  await side(page).getByRole("link", { name: /Of Home Videos/ }).hover();
  await page.mouse.up();
  await page.getByText(/added to “Of Home Videos”/).waitFor();
  assert.deepEqual(page.complaints, []);
});

test("a search in one vault, or in all", async () => {
  const page = await made.open("#vault=Home+Videos");
  const box = page.getByRole("combobox");
  assert.equal(await box.getAttribute("placeholder"), "Search Home Videos");
  await page.evaluate(() => qvideo.page.openAll(qvideo.page.stores));
  // A word that both know.
  const word = await page.evaluate(() => {
    const { stores } = qvideo.page;
    const many = (text) => stores.map(({ search }) => search.find(qvideo.query.parse(text)).length);
    const words = new Set(stores[1].names.name.concat(Array.from(stores[1].order, (row) => stores[1].title(row))).flatMap((name) => name.split(" ")));
    return [...words].find((one) => /^\p{L}{3,}$/u.test(one) && many(one).every((n) => n > 0));
  });
  const many = (folder) => page.evaluate(([folder, word]) => qvideo.page.stores.find((store) => store.folder === folder).search.find(qvideo.query.parse(word)).length, [folder, word]);
  const [home, music] = [await many("Home Videos"), await many("Music Videos")];
  await box.fill(word);
  await page.getByRole("option", { name: `Everything with “${word}”`, exact: true }).click();
  await shows(page, `“${word}”`);
  assert.match(page.url(), /#vault=Home\+Videos&q=/);

  // From there to all of them, and into one of these.
  await page.getByRole("link", { name: "In all vaults" }).click();
  await page.locator("h2.whole", { hasText: "Music Videos" }).waitFor();
  assert.equal(new URL(page.url()).hash, `#q=${word}`);
  assert.equal(await box.getAttribute("aria-label"), "Search all vaults");
  for (const [name, count] of [["Home Videos", home], ["Music Videos", music]]) await page.locator("h2.whole", { hasText: name }).filter({ hasText: `${count} video` }).waitFor();
  await page.evaluate(() => qvideo.page.setVolume(0));
  await page.getByRole("group", { name: "Music Videos", exact: true }).locator(".clip a").first().click();
  await page.waitForFunction(() => qvideo.page.player.playing);
  assert.equal((await playing(page)).vault, "Music Videos");
  assert.match(page.url(), /#vault=Music\+Videos&video=/);
  await page.keyboard.press("Escape"); // the video becomes small, and all vaults are there again
  await page.waitForFunction((word) => location.hash === `#q=${word}`, word);
  await page.getByRole("link", { name: "All of it in Music Videos" }).click();
  await page.waitForFunction(() => qvideo.page.store?.folder === "Music Videos");

  // While writing, in all of them: who is found is said with their vault.
  await page.goto(made.address);
  const person = await page.evaluate(() => { const [home] = qvideo.page.stores; return home.tags.name[home.tagsThatAre(qvideo.PERSON)[0]]; });
  await box.fill(person);
  await page.getByRole("option", { name: new RegExp(`${person}.*Home Videos$`) }).first().click();
  await shows(page, person);
  assert.match(page.url(), /#vault=Home\+Videos&person=/);
  await box.fill("xyzzy");
  await page.getByRole("option", { name: "Everything in all vaults with “xyzzy”" }).click();
  await page.getByText("Nothing was found.").waitFor();
  assert.equal(new URL(page.url()).hash, "#q=xyzzy");
  await page.goto(`${made.address}#q=${encodeURIComponent("year:x")}`);
  await page.getByRole("alert").waitFor();
  assert.deepEqual(page.complaints, []);
});

test("a vault that is taken out of the library", async () => {
  const [there, away] = [join(made.root, "Home Videos"), `${made.root} away`];
  renameSync(there, away);
  try {
    const page = await made.open();
    await page.getByText("“Home Videos” is not here any more.").waitFor();
    assert.deepEqual(await entries(page), ["All vaults", "Music Videos"]);
    const own = await made.browser.newPage();
    await own.goto(pathToFileURL(join(away, "index.html")).href);
    await own.waitForFunction(() => window.qvideo?.page?.store?.whole);
    assert.equal(await own.getByRole("heading", { level: 1 }).textContent(), "Home Videos");
    assert.ok(existsSync(join(made.root, "Music Videos", "index.html")));
  } finally {
    renameSync(away, there);
  }
});
