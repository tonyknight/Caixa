// The queue: what comes next, moved and removed; the menu; what is known of a video; and the same queue the next time.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { shows, vault } from "./open.mjs";

let made;
before(async () => (made = await vault({ videos: 200, long: 30 })));
after(() => made?.close());
afterEach(() => made?.tidy());

const queue = (page) => page.evaluate(() => qvideo.page.queue.entries.map(({ item }) => qvideo.page.store.title(item)));
const at = (page) => page.evaluate(() => qvideo.page.queue.at);
const titles = (page, from, to) => page.evaluate(([from, to]) => [...qvideo.page.store.order.slice(from, to)].map((row) => qvideo.page.store.title(row)), [from, to]);
const lines = (page) => page.locator(".entry-line");
const menu = (page, name) => page.getByRole("menuitem", { name, exact: true }).click();
/** The first videos are on, held, and in the corner. */
async function begin(many = 6) {
  const page = await made.open("#view=videos");
  await page.evaluate((many) => (qvideo.page.play(qvideo.page.store, qvideo.page.store.order.slice(0, many)), qvideo.page.toggle()), many);
  await page.waitForFunction(() => qvideo.page.state.video);
  await page.keyboard.press("Escape");
  await shows(page, "Videos");
  await page.keyboard.press("q");
  await lines(page).first().waitFor();
  return page;
}

test("what comes is shown; a click plays, the button removes, and what plays stays", async () => {
  const page = await begin();
  const first = await titles(page, 0, 6);
  assert.deepEqual((await lines(page).locator(".name").allTextContents()).map((one, k) => one.startsWith(first[k])), Array(6).fill(true));
  assert.equal(await page.locator(".coming p").textContent(), "5 to come");
  await lines(page).nth(2).click();
  assert.equal(await at(page), 2);
  assert.ok((await page.locator(".screen .name").textContent()).startsWith(first[2]));
  assert.equal(await page.locator(".entry-line.past").count(), 2);
  await lines(page).nth(4).hover();
  await lines(page).nth(4).getByRole("button").click();
  assert.deepEqual(await queue(page), first.filter((_, k) => k !== 4));
  await page.getByRole("button", { name: "Clear", exact: true }).click();
  assert.deepEqual(await queue(page), [first[2]]);
  assert.equal(await page.locator(".coming p").textContent(), "This is the last");
  assert.deepEqual(page.complaints, []);
});

test("moved by hand, and with the keys", async () => {
  const page = await begin();
  const [a, b, c, , e, f] = await titles(page, 0, 6);
  const d = (await titles(page, 3, 4))[0];
  const [from, to] = [await lines(page).nth(1).boundingBox(), await lines(page).nth(4).boundingBox()];
  await page.mouse.move(from.x + 120, from.y + 20);
  await page.mouse.down();
  await page.mouse.move(from.x + 120, from.y + 60);
  await page.mouse.move(to.x + 120, to.y + to.height - 4, { steps: 4 });
  await page.mouse.up();
  assert.deepEqual(await queue(page), [a, c, d, e, b, f]);
  assert.equal(await at(page), 0); // to move is not to play
  await page.getByRole("listbox", { name: "Queue" }).focus();
  for (const key of ["End", "Alt+ArrowUp", "Alt+ArrowUp", "ArrowUp", "Delete"]) await page.keyboard.press(key);
  assert.deepEqual(await queue(page), [a, c, f, e, b]);
  await page.keyboard.press("Home");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  assert.equal(await at(page), 1);
});

test("the menu of a video: next, last, its artist, and all that is known of it", async () => {
  const page = await begin(3);
  const [a, b, c] = await titles(page, 0, 3);
  const [x, y] = await titles(page, 5, 7);
  const clip = (k) => page.locator(".clip").nth(k);
  await clip(5).hover();
  await clip(5).getByRole("button").click();
  await menu(page, "Play next");
  assert.deepEqual(await queue(page), [a, x, b, c]);
  await page.getByText(`“${x}” next`).waitFor();
  await clip(6).locator(".name").click({ button: "right" });
  await menu(page, "Play last");
  assert.deepEqual(await queue(page), [a, x, b, c, y]);
  for (const away of [() => page.keyboard.press("Escape"), () => page.mouse.click(700, 20)]) {
    await clip(3).locator(".name").click({ button: "right" });
    await page.locator(".menu").waitFor();
    await away();
    assert.equal(await page.locator(".menu").count(), 0);
  }
  await clip(3).locator("a").focus();
  await page.keyboard.press("Shift+F10"); // (the keys alone)
  await menu(page, "About this video …");
  const about = page.getByRole("dialog");
  await about.getByText("The file").waitFor();
  const said = await about.locator("dl").evaluateAll((all) => Object.fromEntries(all.flatMap((dl) => [...dl.querySelectorAll("dt")].map((dt) => [dt.textContent, dt.nextElementSibling.textContent]))));
  assert.match(said.Where, /\.mp4$/);
  assert.match(said.Picture, /^\S.*\d+ × \d+/);
  assert.ok(said.Artist && said.Size && said.Length === "0:30");
  const [artist] = await about.locator("dd a").allTextContents();
  await about.getByRole("link", { name: artist }).first().click();
  await shows(page, artist);
  assert.equal(await about.count(), 0);
  assert.deepEqual(page.complaints, []);
});

test("the queue is there the next time, and nothing is on until somebody asks for it", async () => {
  const page = await made.open("#view=videos");
  await page.evaluate(() => {
    const { store } = qvideo.page;
    qvideo.page.play(store, store.order.slice(0, 40), 3, true);
  });
  await page.waitForFunction(() => qvideo.page.player.time > 0);
  await page.waitForTimeout(400);
  const before = await queue(page);
  await page.goto(`${made.address}#view=artists`);
  await page.reload();
  await page.waitForFunction(() => window.qvideo?.page?.store.whole);
  assert.deepEqual(await queue(page), before);
  assert.equal(await page.locator(".screen").isVisible(), false);
  assert.equal(await page.evaluate(() => qvideo.page.queue.shuffled), true);
  await page.keyboard.press(" ");
  await page.waitForFunction((title) => qvideo.page.player.playing && document.querySelector("h1").textContent.startsWith(title), before[0]);
  assert.deepEqual(page.complaints, []);
});
