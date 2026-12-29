// The keys, the computer's media keys, and what the computer shows of what plays.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { shows, vault } from "./open.mjs";

let made;
before(async () => (made = await vault({ videos: 200, long: 40 })));
after(() => made?.close());
afterEach(() => made?.tidy());

const now = (page) => page.evaluate(() => ({ playing: qvideo.page.player.playing, at: qvideo.page.queue.at, time: qvideo.page.player.time, muted: qvideo.page.muted, shuffled: qvideo.page.queue.shuffled, repeat: qvideo.page.queue.repeat, queue: qvideo.page.withQueue, speed: qvideo.page.player.speed }));
const play = async (page) => {
  await page.evaluate(() => qvideo.page.play(qvideo.page.store, qvideo.page.store.order));
  await page.waitForFunction(() => qvideo.page.player.time > 0);
};

test("every key", async () => {
  const page = await made.open("#view=videos");
  await page.keyboard.press(" "); // with nothing on, it scrolls as in any page
  assert.equal((await now(page)).playing, false);
  await play(page);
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
  assert.equal((await press(">")).speed, 1.25);
  assert.equal((await press("<")).speed, 1);
  assert.equal((await press("r")).repeat, "all");
  assert.equal((await press("s")).shuffled, true);
  assert.equal((await press("q")).queue, true);
  assert.equal((await press("q")).queue, false);
  await press("/");
  const box = page.getByRole("combobox", { name: "Search" });
  assert.ok(await box.evaluate((one) => one === document.activeElement));
  await page.keyboard.type("msrqf /");
  assert.equal(await box.inputValue(), "msrqf /"); // whoever writes, writes
  assert.deepEqual(page.complaints, []);
});

test("Escape makes a video small, then goes back, and never out of the page", async () => {
  const page = await made.open("#view=genres");
  await page.locator(".tile").first().click();
  await page.locator(".clip").first().waitFor();
  const found = await page.evaluate(() => location.hash);
  await page.locator(".clip > a").first().click();
  await page.waitForFunction(() => qvideo.page.state.video);
  await page.keyboard.press("Escape");
  await page.waitForFunction((hash) => location.hash === hash && document.querySelector(".screen").classList.contains("small"), found);
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => qvideo.page.state.video); // (as it was)
  for (let k = 0; k < 5; k++) {
    await page.keyboard.press("Escape");
    await page.waitForTimeout(60);
  }
  assert.ok(await page.evaluate(() => Boolean(window.qvideo)));
});

test("after a click on a button, Space still plays and pauses; with the keys it presses the button", async () => {
  const page = await made.open("#view=videos");
  await play(page);
  const next = page.locator(".screen").getByRole("button", { name: "Next", exact: true });
  await next.click();
  await page.keyboard.press(" ");
  assert.deepEqual([(await now(page)).at, (await now(page)).playing], [1, false]);
  await next.focus();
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
  await page.goto(`${made.address}#view=videos`);
  await page.waitForFunction(() => window.qvideo?.page?.store.whole);
  await play(page);
  await shows(page, await page.evaluate(() => qvideo.said(qvideo.page.store, qvideo.page.current.row)[0]));
  const shown = () => page.evaluate(() => ({ title: navigator.mediaSession.metadata.title, artist: navigator.mediaSession.metadata.artist, state: navigator.mediaSession.playbackState }));
  const is = () => page.evaluate(() => {
    const { store, queue } = qvideo.page;
    const row = queue.current;
    return { title: store.title(row), artist: store.who(row, "artist").map((name) => store.names.name[name]).join(", ") };
  });
  assert.deepEqual(await shown(), { ...(await is()), state: "playing" });
  await page.evaluate(() => window.does.nexttrack());
  assert.deepEqual(await shown(), { ...(await is()), state: "playing" });
  assert.equal((await now(page)).at, 1);
  await page.evaluate(() => window.does.pause());
  assert.equal((await shown()).state, "paused");
  await page.waitForFunction(() => qvideo.page.player.ready);
  await page.evaluate(() => (window.does.seekto({ seekTime: 12 }), window.does.seekforward({}), window.does.play()));
  assert.ok((await now(page)).time >= 21 && (await now(page)).playing);
});
