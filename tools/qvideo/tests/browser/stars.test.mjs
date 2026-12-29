// What was watched, and the stars.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault({ videos: 100, long: 4 })));
after(() => made?.close());
afterEach(() => made?.tidy());

/** A service that only writes down what it is told. */
const served = (page) => page.evaluate(() => {
  window.told = [];
  qvideo.page.store.service = { played: (mark) => window.told.push(["played", mark]), stars: (marks, many) => window.told.push(["stars", marks, many]) };
});
const play = (page, at = 0) => page.evaluate((at) => qvideo.page.play(qvideo.page.store, qvideo.page.store.order, at), at);
const row = (page) => page.evaluate(() => {
  const { store, current } = qvideo.page;
  return { mark: store.mark(current.row), plays: store.plays[current.row], last: store.last[current.row], stars: store.stars[current.row] };
});

test("what was watched to its half was played; this browser remembers it for the first page", async () => {
  const page = await made.open();
  await play(page);
  const before = await row(page);
  await page.evaluate(() => qvideo.page.player.seek(3.2)); // to its end, but not watched
  await page.waitForFunction(() => qvideo.page.queue.at === 1);
  await page.evaluate(() => qvideo.page.previous());
  assert.equal((await row(page)).last, before.last);
  await page.waitForFunction((last) => qvideo.page.store.last[qvideo.page.current.row] > last, before.last);
  assert.equal((await row(page)).plays, before.plays); // (no file has it)
  await page.goto(made.address);
  await page.reload();
  const first = page.getByRole("group", { name: "Watched lately" }).locator(".clip > a").first();
  await first.waitFor();
  assert.match(await first.getAttribute("href"), new RegExp(before.mark));
  assert.deepEqual(page.complaints, []);
});

test("with the service it is one play more", async () => {
  const page = await made.open();
  await served(page);
  await play(page, 3);
  const { mark, plays } = await row(page);
  await page.waitForFunction(() => window.told.length);
  assert.deepEqual(await page.evaluate(() => window.told), [["played", mark]]);
  assert.equal(await page.evaluate((mark) => qvideo.page.store.plays[qvideo.page.store.find(mark)], mark), plays + 1);
});

test("stars: beneath the video, with the keys, and from the menu; only where they are kept", async () => {
  const page = await made.open("#q=stars:0");
  await page.locator(".clip > a").first().click();
  await page.waitForFunction(() => qvideo.page.state.video);
  assert.equal(await page.locator(".rating").count(), 0);
  await page.keyboard.press("4");
  assert.equal((await row(page)).stars, 0);
  await served(page);
  await page.evaluate(() => (qvideo.page.player.pause(), qvideo.page.follow(true)));
  const { mark } = await row(page);
  await page.getByRole("button", { name: "3 stars" }).click();
  assert.equal((await row(page)).stars, 3);
  assert.equal(await page.locator(".rating .given").count(), 3);
  await page.getByRole("button", { name: "3 stars" }).click(); // the same once more takes them away
  assert.equal((await row(page)).stars, 0);
  await page.keyboard.press("5");
  assert.equal(await page.locator(".rating .given").count(), 5);
  await page.keyboard.press("0");
  await page.locator(".watched").getByRole("button", { name: "More" }).click();
  await page.getByRole("menuitem", { name: "Stars …" }).click();
  await page.getByRole("menuitemradio", { name: "★★", exact: true }).click();
  assert.deepEqual((await page.evaluate(() => window.told)).filter(([what]) => what === "stars"), [3, 0, 5, 0, 2].map((many) => ["stars", [mark], many]));
  assert.ok(await page.evaluate((mark) => [...qvideo.page.store.search.find(qvideo.query.parse("stars:2"))].includes(qvideo.page.store.find(mark)), mark));
  assert.deepEqual(page.complaints, []);
});
