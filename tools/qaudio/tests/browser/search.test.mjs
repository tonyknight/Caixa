// The search box: what is suggested, what Enter does, and the query as tags.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault()));
after(() => made?.close());
afterEach(async () => made?.tidy());

const box = (page) => page.getByRole("combobox", { name: "Search" });
const options = (page) => page.locator(".suggestions li");
const headed = (page, text) => page.waitForFunction((text) => document.querySelector("h1")?.textContent === text, text);
const state = (page) => page.evaluate(() => qaudio.page.state);
const tags = (page) => page.locator(".tag .change").allTextContents();

test("who is called so comes first, and Enter opens them", async () => {
  const page = await made.open();
  const name = await page.evaluate(() => qaudio.page.store.names.name[qaudio.page.store.centred()[30]]);
  await box(page).pressSequentially(name.toLowerCase());
  assert.equal(await options(page).first().locator(".text").textContent(), name);
  assert.equal(await options(page).first().getAttribute("aria-selected"), "true");
  await page.keyboard.press("Enter");
  await headed(page, name);
  assert.equal(await box(page).inputValue(), "");
  assert.ok(await options(page).first().isHidden());
});

test("an album and a song by arrows and by a click", async () => {
  const page = await made.open("#view=albums");
  const { album, title, row } = await page.evaluate(() => {
    const { store } = qaudio.page;
    const row = store.order[500];
    return { row, album: store.albums.title[store.album[row]], title: store.title(row) };
  });
  await box(page).fill(album);
  await options(page).filter({ hasText: album }).first().click();
  await headed(page, album);
  await box(page).fill(title);
  const song = options(page).filter({ hasText: title }).first();
  for (let k = 0; k < 12 && (await song.getAttribute("aria-selected")) !== "true"; k++) await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => qaudio.page.player.playing);
  const playing = await page.evaluate(() => ({ title: qaudio.page.store.title(qaudio.page.current.row), many: qaudio.page.queue.size, album: qaudio.page.store.inAlbum.of(qaudio.page.store.album[qaudio.page.current.row]).length }));
  assert.equal(playing.title, title);
  assert.equal(playing.many, playing.album); // the rest of its album follows
  await headed(page, album); // and one stays where one was
  assert.ok(row >= 0);
});

test("everything with a word", async () => {
  const page = await made.open();
  await box(page).fill("silver");
  await options(page).filter({ hasText: "Everything with" }).click();
  await headed(page, "“silver”");
  assert.deepEqual(await tags(page), ["silver"]);
  // more words narrow it: now there is a query, Enter adds to it
  await box(page).pressSequentially("salt");
  assert.match(await options(page).first().textContent(), /Everything with “salt”/);
  await page.keyboard.press("Enter");
  await headed(page, "“silver salt”");
  assert.deepEqual(await state(page), { q: "silver salt" });
  await page.getByRole("button", { name: "Remove silver" }).click();
  await headed(page, "“salt”");
  await page.getByRole("button", { name: "Clear the search" }).click();
  await headed(page, "Music");
  await page.goBack();
  await headed(page, "“salt”");
  assert.deepEqual(await tags(page), ["salt"]);
});

test("a field, its values, and a part that is changed", async () => {
  const page = await made.open("#view=songs");
  await box(page).pressSequentially("gen");
  await options(page).filter({ hasText: "genre:" }).click();
  await box(page).pressSequentially("ja");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Tab");
  await page.waitForFunction(() => qaudio.page.state.q === "genre:Jazz");
  assert.equal((await state(page)).view, "songs"); // the view one is in is narrowed
  assert.deepEqual(await tags(page), ["genre: Jazz"]);
  await box(page).press("Backspace");
  assert.equal(await box(page).inputValue(), "genre:Jazz");
  await box(page).fill("year:1975-1979");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => qaudio.page.state.q === "year:1975..1979");
});

test("what cannot be read is said, and changes nothing", async () => {
  const page = await made.open();
  await box(page).fill("genr:jazz");
  await page.keyboard.press("Enter");
  assert.match(await page.locator(".wrong").textContent(), /^genr:: There is no “genr”/);
  await headed(page, "Music");
  await box(page).fill("genre:jazz");
  assert.ok(await page.locator(".wrong").isHidden());
  await page.goto(`${made.address}#q=year:abc`);
  await page.getByRole("alert").getByText("A year is written").waitFor();
  assert.equal(await box(page).inputValue(), "year:abc");
  assert.deepEqual(page.complaints, []);
});

test("Escape closes, then leaves; the arrow asks for the fields", async () => {
  const page = await made.open();
  await box(page).focus();
  assert.ok(await page.locator(".suggestions").isHidden());
  await page.keyboard.press("ArrowDown");
  assert.ok((await options(page).allTextContents()).some((one) => one.startsWith("genre:")));
  await page.keyboard.press("Escape");
  assert.ok(await page.locator(".suggestions").isHidden());
  await page.keyboard.press("Escape");
  assert.ok(!(await box(page).evaluate((one) => one === document.activeElement)));
});
