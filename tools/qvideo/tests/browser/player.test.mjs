// The player: its buttons, the small pictures along the line, full screen and small, what cannot be played, and the place in a long video.
import assert from "node:assert/strict";
import { rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { shows, vault } from "./open.mjs";

let [made, long] = [];
before(async () => ([made, long] = await Promise.all([vault({ videos: 200, long: 30 }), vault({ videos: 8, long: 700 })])));
after(() => Promise.all([made?.close(), long?.close()]));
afterEach(() => Promise.all([made?.tidy(), long?.tidy()]));

const now = (page) => page.evaluate(() => {
  const { player, queue, muted, state } = qvideo.page;
  return { playing: player.playing, time: player.time, speed: player.film.playbackRate, sound: player.film.volume, at: queue.at, muted, video: Boolean(state.video) };
});
const playing = (page) => page.waitForFunction(() => qvideo.page.player.playing && qvideo.page.player.film.currentTime > 0.05);
const screen = (page) => page.locator(".screen");
const press = (page, name) => screen(page).getByRole("button", { name, exact: true }).click();
async function begin(from = made, at = 0, options) {
  const page = await from.open("#view=videos", options);
  await page.locator(".clip > a").nth(at).click();
  await playing(page);
  return page;
}

test("play, pause, the next, the one before, and another place", async () => {
  const page = await begin();
  const names = await page.evaluate(() => [0, 1].map((k) => qvideo.page.store.title(qvideo.page.store.order[k])));
  await press(page, "Pause");
  assert.equal((await now(page)).playing, false);
  await press(page, "Next");
  await page.waitForFunction((name) => document.querySelector("h1").textContent.startsWith(name), names[1]);
  await press(page, "Previous");
  await page.waitForFunction((name) => document.querySelector("h1").textContent.startsWith(name), names[0]);
  await page.waitForFunction(() => qvideo.page.player.film.readyState > 2);
  await screen(page).hover();
  await press(page, "Pause");
  const line = page.getByRole("slider", { name: "Place in the video" });
  const { x, y, width, height } = await line.boundingBox();
  await page.mouse.move(x + width * 0.34, y + height / 2);
  const peek = page.locator(".peek");
  assert.equal(await peek.locator(".strip").evaluate((one) => one.style.getPropertyValue("--at")), "3"); // of ten
  assert.equal(await peek.locator(".time").textContent(), "0:10");
  await page.mouse.click(x + width / 2, y + height / 2);
  assert.ok(Math.abs((await now(page)).time - 15) < 0.5);
  await page.mouse.move(600, 5);
  assert.equal(await peek.isVisible(), false);
  assert.deepEqual(page.complaints, []);
});

test("volume, silence and speed", async () => {
  const page = await begin();
  await page.getByRole("slider", { name: "Volume" }).fill("0.5");
  const { sound } = await now(page);
  assert.ok(sound > 0 && sound <= 0.25);
  await press(page, "Mute");
  assert.equal((await now(page)).sound, 0);
  await press(page, "Sound on");
  assert.equal((await now(page)).sound, sound);
  await press(page, "Speed: 1");
  await page.getByRole("menuitemradio", { name: "1.5×" }).click();
  assert.equal((await now(page)).speed, 1.5);
  await press(page, "Next");
  await playing(page);
  assert.equal((await now(page)).speed, 1.5); // it stays so, until the page is closed
  await page.reload();
  await page.waitForFunction(() => window.qvideo?.page?.store.whole);
  const later = await now(page);
  assert.deepEqual([later.speed, await page.evaluate(() => qvideo.page.volume)], [1, 0.5]);
});

test("full screen, and small again; what lies on the picture goes when nothing moves", async () => {
  const page = await begin();
  await press(page, "Full screen");
  await page.waitForFunction(() => document.fullscreenElement?.matches(".screen"));
  assert.deepEqual(await screen(page).evaluate((one) => [one.clientWidth, one.clientHeight]), [1280, 800]);
  await page.waitForFunction(() => document.querySelector(".screen").classList.contains("rested"));
  await page.mouse.move(500, 300);
  assert.equal(await screen(page).evaluate((one) => one.classList.contains("rested")), false);
  await page.keyboard.press("f");
  await page.waitForFunction(() => !document.fullscreenElement);
  await press(page, "Small window");
  await shows(page, "Videos");
  assert.ok((await screen(page).boundingBox()).width < 400);
  await playing(page);
  await page.locator(".side").getByRole("link", { name: "Genres" }).click();
  await shows(page, "Genres");
  await playing(page); // one looks at something else, and it goes on
  await page.keyboard.press("f"); // from the corner to the whole screen
  await page.waitForFunction(() => document.fullscreenElement);
  await page.goBack();
  await page.waitForFunction(() => !document.fullscreenElement);
  await page.waitForFunction(() => document.querySelector(".screen").classList.contains("small"));
  await press(page, "Stop");
  assert.equal(await screen(page).isVisible(), false);
  assert.deepEqual(page.complaints, []);
});

test("what this browser cannot play says so in one sentence, and is passed over in a queue", async () => {
  const page = await made.open("#view=videos");
  const paths = await page.evaluate(() => [...qvideo.page.store.order.slice(20, 22)].map((row) => ((qvideo.page.store.browser[row] = 1), qvideo.page.store.path(row))));
  for (const path of paths) {
    rmSync(join(made.root, path));
    writeFileSync(join(made.root, path), "no film");
  }
  const play = (at) => page.evaluate((at) => qvideo.page.play(qvideo.page.store, qvideo.page.store.order, at), at);
  await play(20);
  await page.getByRole("alert").waitFor();
  assert.equal(await page.getByRole("alert").textContent(), `This browser cannot play this video, but another player on this computer can: “${paths[0]}”.`);
  assert.equal((await now(page)).playing, false); // it was asked for: so it stays there
  await play(19);
  await playing(page);
  await page.evaluate(() => qvideo.page.player.seek(29.8));
  await page.waitForFunction(() => qvideo.page.queue.at === 22 && qvideo.page.player.playing && qvideo.page.player.time > 0);
  assert.equal(await page.locator(".notes p", { hasText: "was passed over: this browser cannot play it." }).count(), 2);
  assert.equal(await page.getByRole("alert").count(), 0);
});

test("a long video goes on where it was left, also after the page was closed", async () => {
  const page = await begin(long, 1);
  await page.evaluate(() => qvideo.page.player.seek(321));
  await page.waitForFunction(() => qvideo.page.player.time > 321);
  await press(page, "Next");
  await press(page, "Previous");
  await page.waitForFunction(() => qvideo.page.player.playing && qvideo.page.player.time > 321);
  await page.getByText("It goes on at 5:21.").first().waitFor();
  await page.keyboard.press(" ");
  await page.reload();
  await page.waitForFunction(() => window.qvideo?.page?.store.whole && qvideo.page.player.ready);
  assert.deepEqual([(await now(page)).playing, Math.floor((await now(page)).time)], [false, 321]);
  await page.goto(long.address);
  const shelf = page.getByRole("group", { name: "Go on" });
  assert.equal(await shelf.locator(".clip").count(), 1);
  assert.ok((await shelf.locator(".far").evaluate((one) => Number(one.style.getPropertyValue("--at")))) > 0.45);
  await shelf.locator(".clip > a").click();
  await page.waitForFunction(() => qvideo.page.player.playing && qvideo.page.player.time > 321);
  await page.getByRole("button", { name: "From the beginning" }).click();
  await page.waitForFunction(() => qvideo.page.player.time < 5);
  await page.evaluate(() => qvideo.page.player.seek(690)); // near its end there is nothing to go on with
  await page.waitForFunction(() => qvideo.page.player.time > 690);
  await page.keyboard.press("Escape");
  await shows(page, "Music Videos");
  await press(page, "Stop");
  await page.locator(".side").getByRole("link", { name: "Artists" }).click();
  await page.locator(".side").getByRole("link", { name: "Home" }).click();
  await shows(page, "Music Videos");
  assert.equal(await page.getByRole("group", { name: "Go on" }).count(), 0);
  assert.deepEqual(page.complaints, []);
});

test("on a telephone nothing of it lies outside the page", async () => {
  const page = await begin(made, 0, { viewport: { width: 360, height: 740 } });
  const out = await screen(page).locator("*").evaluateAll((all) => all.filter((one) => one.checkVisibility() && one.getBoundingClientRect().right > innerWidth).map((one) => one.className));
  assert.deepEqual(out, []);
  await page.getByRole("button", { name: "Queue", exact: true }).click();
  assert.equal((await page.locator(".coming").boundingBox()).width, 360);
});
