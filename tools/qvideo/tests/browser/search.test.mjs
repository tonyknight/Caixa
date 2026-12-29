// The search box: what is suggested, what Enter does, and the query as tags.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { shows, vault } from "./open.mjs";

let [music, home] = [];
before(async () => ([music, home] = await Promise.all([vault(), vault({ purpose: "home" })])));
after(() => Promise.all([music?.close(), home?.close()]));
afterEach(() => Promise.all([music?.tidy(), home?.tidy()]));

const box = (page) => page.getByRole("combobox", { name: "Search" });
const options = (page) => page.locator(".suggestions li");
const state = (page) => page.evaluate(() => qvideo.page.state);
const tags = (page) => page.locator(".tag .change").allTextContents();
const asks = (page, q) => page.waitForFunction((q) => qvideo.page.state.q === q, q);

test("who is called so comes first, and Enter opens them", async () => {
  const page = await music.open();
  const name = await page.evaluate(() => qvideo.page.store.names.name[qvideo.page.store.artists()[30]]);
  await box(page).pressSequentially(name.toLowerCase());
  assert.equal(await options(page).first().locator(".text").textContent(), name);
  assert.equal(await options(page).first().getAttribute("aria-selected"), "true");
  await page.keyboard.press("Enter");
  await shows(page, name);
  assert.equal(await box(page).inputValue(), "");
  assert.ok(await options(page).first().isHidden());
  assert.deepEqual(page.complaints, []);
});

test("a video by the arrows, and a person at home by a click", async () => {
  const page = await music.open("#view=videos");
  const title = await page.evaluate(() => qvideo.page.store.title(qvideo.page.store.order[300]));
  await box(page).fill(title);
  const one = options(page).filter({ hasText: title }).filter({ has: page.locator(".kind", { hasText: "video" }) }).first();
  for (let k = 0; k < 12 && (await one.getAttribute("aria-selected")) !== "true"; k++) await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await page.waitForFunction((title) => qvideo.page.player.playing && document.querySelector("h1").textContent.startsWith(title), title);
  assert.ok(await page.evaluate(() => qvideo.page.queue.size === qvideo.company(qvideo.page.store, qvideo.page.current.row).length)); // the rest of the artist follows

  const other = await home.open();
  const name = await other.evaluate(() => qvideo.page.store.tags.name[qvideo.page.store.tagsThatAre(qvideo.PERSON)[0]]);
  await box(other).fill(name);
  await options(other).filter({ hasText: name }).first().click();
  await shows(other, name);
  assert.deepEqual([...page.complaints, ...other.complaints], []);
});

test("everything with a word", async () => {
  const page = await music.open();
  const [word, more] = await page.evaluate(() => qvideo.words(qvideo.page.store.title(qvideo.page.store.order.find((row) => /^\w{4,} \w{4,}/.test(qvideo.page.store.title(row))))).trim().split(" "));
  await box(page).fill(word);
  await options(page).filter({ hasText: "Everything with" }).click();
  await shows(page, `“${word}”`);
  assert.deepEqual(await tags(page), [word]);
  // more words narrow it: now there is a query, Enter adds to it
  await box(page).pressSequentially(more);
  assert.match(await options(page).first().textContent(), new RegExp(`Everything with “${more}”`));
  await page.keyboard.press("Enter");
  await shows(page, `“${word} ${more}”`);
  assert.deepEqual(await state(page), { q: `${word} ${more}` });
  assert.ok((await page.locator(".clip").count()) >= 1);
  await page.getByRole("button", { name: `Remove ${word}` }).click();
  await shows(page, `“${more}”`);
  await page.getByRole("button", { name: "Clear the search" }).click();
  await shows(page, "Music Videos");
  await page.goBack();
  await shows(page, `“${more}”`);
  assert.deepEqual(await tags(page), [more]);
});

test("a field, its values, and a part that is changed", async () => {
  const page = await music.open("#view=artists");
  const all = await page.locator(".top p.quiet").textContent();
  await box(page).pressSequentially("gen");
  await options(page).filter({ hasText: "genre:" }).click();
  const genre = await options(page).first().locator(".text").textContent();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Tab");
  await page.waitForFunction(() => qvideo.page.state.q?.startsWith("genre:"));
  assert.equal((await state(page)).view, "artists"); // the view one is in is narrowed
  assert.deepEqual(await tags(page), [`genre: ${genre}`]);
  assert.ok(parseInt(await page.locator(".top p.quiet").textContent(), 10) < parseInt(all, 10));
  await box(page).press("Backspace");
  assert.match(await box(page).inputValue(), /^genre:/);
  await box(page).fill("year:1985-1989");
  await page.keyboard.press("Enter");
  await asks(page, "year:1985..1989");
  await page.goto(`${music.address}#q=year:1985..1989`);
  await page.locator(".orders").getByRole("link", { name: "Newest first" }).click();
  await page.waitForFunction(() => qvideo.page.state.sort === "-year");
  const years = await page.locator(".clip .more").evaluateAll((all) => all.map((one) => Number(/\d{4}/.exec(one.textContent)[0])));
  assert.deepEqual(years, [...years].sort((a, b) => b - a));
  assert.deepEqual(page.complaints, []);
});

test("what cannot be read is said, and changes nothing", async () => {
  const page = await music.open();
  await box(page).fill("genr:jazz");
  await page.keyboard.press("Enter");
  assert.match(await page.locator(".wrong").textContent(), /^genr:: There is no “genr”/);
  await shows(page, "Music Videos");
  await box(page).fill("genre:jazz");
  assert.ok(await page.locator(".wrong").isHidden());
  await page.goto(`${music.address}#q=year:abc`);
  await page.getByRole("alert").getByText("A year is written").waitFor();
  assert.equal(await box(page).inputValue(), "year:abc");
  assert.deepEqual(page.complaints, []);
});

test("Escape closes, then leaves; the arrow asks for the fields", async () => {
  const page = await home.open();
  await box(page).focus();
  assert.ok(await page.locator(".suggestions").isHidden());
  await page.keyboard.press("ArrowDown");
  const fields = await options(page).allTextContents();
  assert.ok(fields.some((one) => one.startsWith("with:")) && !fields.some((one) => one.startsWith("artist:")));
  await page.keyboard.press("Escape");
  assert.ok(await page.locator(".suggestions").isHidden());
  await page.keyboard.press("Escape");
  assert.ok(!(await box(page).evaluate((one) => one === document.activeElement)));
});
