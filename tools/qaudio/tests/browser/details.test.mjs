// Everything about one song, and the words of the songs.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault({ recordings: 1200, artists: 40 })));
after(() => made?.close());
afterEach(() => made?.tidy());

const facts = (page) => page.locator("dialog dl").evaluateAll((all) => Object.fromEntries(all.flatMap((one) => [...one.querySelectorAll("dt")].map((what) => [what.textContent, what.nextElementSibling.textContent]))));
const about = async (page, line) => {
  const song = page.locator(".list .song[id]").nth(line);
  await song.locator(".length").click({ button: "right" });
  await page.getByRole("menuitem", { name: "About this song …" }).click();
  await page.locator("dialog dl").first().waitFor();
};

test("everything about a song", async () => {
  const page = await made.open("#view=songs");
  const title = await page.locator(".list .song[id] .title .name").nth(3).textContent();
  await about(page, 3);
  assert.equal(await page.locator("dialog h2").textContent(), title);
  const said = await facts(page);
  assert.match(said.Where, new RegExp(`^.+/\\d{4} .+/\\d\\d ${title}\\.mp3$`));
  assert.equal(said.Sound, "MP3, 64 kbit/s, 44.1 kHz, stereo");
  assert.match(said.Track, /^\d+ of \d+$/);
  assert.match(said.Loudness, /^-\d+\.\d LUFS, -1\.0 dB at its loudest$/);
  assert.equal(said.Length, "0:04");
  await page.keyboard.press("Escape");
  await page.locator("dialog").waitFor({ state: "detached" });
  await about(page, 3);
  await page.locator("dialog").getByRole("link", { name: said.Artist, exact: true }).click();
  await page.getByRole("heading", { level: 1, name: said.Artist }).waitFor();
  await page.locator("dialog").waitFor({ state: "detached" });
  assert.deepEqual(page.complaints, []);
});

test("songs by their words, which are read then", async () => {
  const page = await made.open();
  const { title, word, read } = await page.evaluate(() => {
    const { store } = qaudio.page;
    const row = [...store.order].find((one) => store.id[one] % 10 === 0);
    return { title: store.title(row), word: store.title(row).split(" ").at(-1), read: Boolean(store.lyrics) };
  });
  assert.equal(read, false);
  await page.goto(`${made.address}#q=${encodeURIComponent(`lyrics:"${title} over and"`)}`);
  await page.locator(".list .song[id]").first().waitFor();
  assert.equal(await page.locator(".list .song[id] .title .name").first().textContent(), title);
  assert.equal(await page.getByRole("heading", { level: 1 }).textContent(), `“${title} over and”`);
  const [found, all] = await page.evaluate((word) => [qaudio.page.store.search.find(qaudio.query.parse(`lyrics:${word}`)).length, qaudio.page.store.search.find(qaudio.query.parse("lyrics:over")).length], word);
  assert.ok(found >= 1 && found < all);
  assert.equal(all, 120); // every tenth has some
  await about(page, 0);
  assert.match(await page.locator("dialog .words").textContent(), new RegExp(`^${title}\\nover and over`));
  assert.deepEqual(page.complaints, []);
});
