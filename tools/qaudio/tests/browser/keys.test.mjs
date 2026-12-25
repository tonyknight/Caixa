// The keys, the computer's media keys, and what the computer shows of what plays.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault({ recordings: 400, artists: 20, long: 40 })));
after(() => made?.close());
afterEach(async () => made?.tidy());

const now = (page) => page.evaluate(() => ({ playing: qaudio.page.player.playing, at: qaudio.page.queue.at, time: qaudio.page.player.time, muted: qaudio.page.muted, shuffled: qaudio.page.queue.shuffled, repeat: qaudio.page.queue.repeat, queue: qaudio.page.withQueue }));
/** Play the songs that are longer than ten seconds. */
const play = (page) => page.evaluate(() => qaudio.page.play(qaudio.page.store, qaudio.page.store.order.filter((row) => qaudio.page.store.length[row] > 20)));

test("every key", async () => {
  const page = await made.open("#view=songs");
  await play(page);
  await page.waitForFunction(() => qaudio.page.player.time > 0);
  const press = async (key) => (await page.keyboard.press(key), now(page));
  assert.equal((await press(" ")).playing, false);
  assert.equal((await press(" ")).playing, true);
  await press(" ");
  assert.ok((await press("ArrowRight")).time >= 10);
  assert.ok((await press("ArrowLeft")).time < 2);
  assert.equal((await press("Shift+ArrowRight")).at, 1);
  assert.equal((await press("Shift+ArrowLeft")).at, 0);
  assert.equal((await press("m")).muted, true);
  assert.equal((await press("M")).muted, false);
  assert.equal((await press("r")).repeat, "all");
  assert.equal((await press("s")).shuffled, true);
  assert.equal((await press("q")).queue, true);
  assert.equal((await press("q")).queue, false);
  await press("/");
  assert.ok(await page.getByRole("combobox", { name: "Search" }).evaluate((one) => one === document.activeElement));
  await page.keyboard.type("msrq /");
  assert.equal(await page.getByRole("combobox", { name: "Search" }).inputValue(), "msrq /"); // whoever writes, writes
  assert.deepEqual(page.complaints, []);
});

test("Escape goes back, and never out of the page", async () => {
  const page = await made.open("#view=albums");
  const views = () => page.evaluate(() => location.hash);
  await page.locator(".tile").first().click();
  await page.locator(".about").waitFor();
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => location.hash === "#view=albums");
  for (let k = 0; k < 3; k++) await page.keyboard.press("Escape");
  await page.waitForTimeout(100);
  assert.equal(await views(), "#view=albums");
  await page.goForward();
  await page.locator(".about").waitFor();
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => location.hash === "#view=albums");
});

test("after a click on a button, Space still plays and pauses; with the keys it presses the button", async () => {
  const page = await made.open("#view=songs");
  await play(page);
  await page.locator(".player").getByRole("button", { name: "Next", exact: true }).click();
  await page.keyboard.press(" ");
  assert.deepEqual([(await now(page)).at, (await now(page)).playing], [1, false]);
  await page.locator(".player").getByRole("button", { name: "Next", exact: true }).focus();
  await page.keyboard.press(" ");
  assert.equal((await now(page)).at, 2);
});

test("the computer's media keys, and what it shows", async () => {
  const context = await made.browser.newContext();
  const page = await context.newPage();
  await page.addInitScript(() => {
    window.does = {};
    navigator.mediaSession.setActionHandler = (name, act) => (window.does[name] = act);
  });
  await page.goto(`${made.address}#view=songs`);
  await page.waitForFunction(() => window.qaudio?.page?.store.whole);
  await play(page);
  const shows = () => page.evaluate(() => ({ title: navigator.mediaSession.metadata.title, artist: navigator.mediaSession.metadata.artist, album: navigator.mediaSession.metadata.album, state: navigator.mediaSession.playbackState }));
  const is = () => page.evaluate(() => {
    const { store, queue } = qaudio.page;
    const row = queue.current;
    return { title: store.title(row), artist: store.names.name[store.who(row, "artist")[0]], album: store.albums.title[store.album[row]] };
  });
  assert.deepEqual(await shows(), { ...(await is()), state: "playing" });
  await page.evaluate(() => window.does.nexttrack());
  assert.deepEqual(await shows(), { ...(await is()), state: "playing" });
  assert.equal((await now(page)).at, 1);
  await page.evaluate(() => window.does.pause());
  assert.equal((await shows()).state, "paused");
  await page.evaluate(() => (window.does.seekto({ seekTime: 12 }), window.does.seekforward({}), window.does.play()));
  assert.ok((await now(page)).time >= 21 && (await now(page)).playing);
});
