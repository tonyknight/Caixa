// The queue: what comes next, moved and removed; the menu; and the same the next time.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { vault } from "./open.mjs";

let made;
before(async () => (made = await vault({ recordings: 400, artists: 20, long: 40 })));
after(() => made?.close());
afterEach(async () => made?.tidy());

const queue = (page) => page.evaluate(() => qaudio.page.queue.entries.map(({ item }) => qaudio.page.store.title(item)));
const at = (page) => page.evaluate(() => qaudio.page.queue.at);
const titles = (page, from, to) => page.evaluate(([from, to]) => [...qaudio.page.store.order.slice(from, to)].map((row) => qaudio.page.store.title(row)), [from, to]);
const lines = (page) => page.locator(".entry-line");
const menu = (page, name) => page.getByRole("menuitem", { name, exact: true }).click();
/** The first songs play, and are held. */
async function begin(many = 6) {
  const page = await made.open("#view=songs");
  await page.evaluate((many) => (qaudio.page.play(qaudio.page.store, qaudio.page.store.order.slice(0, many)), qaudio.page.toggle()), many);
  await page.getByRole("button", { name: "Queue", exact: true }).click();
  await lines(page).first().waitFor();
  return page;
}

test("what comes is shown; a click plays, the button removes, and what plays stays", async () => {
  const page = await begin();
  const first = await titles(page, 0, 6);
  assert.deepEqual(await lines(page).locator(".name").allTextContents(), first);
  assert.equal(await page.locator(".coming p").textContent(), "5 to come");
  await lines(page).nth(2).click();
  assert.equal(await at(page), 2);
  assert.equal(await page.locator(".player .name").textContent(), first[2]);
  assert.equal(await page.locator(".entry-line.past").count(), 2);
  await lines(page).nth(4).hover();
  await page.getByRole("button", { name: `Remove ${first[4]}` }).first().click();
  assert.deepEqual(await queue(page), first.filter((_, k) => k !== 4));
  await page.getByRole("button", { name: "Clear", exact: true }).click();
  assert.deepEqual(await queue(page), [first[2]]);
  assert.equal(await page.locator(".coming p").textContent(), "This is the last");
  assert.deepEqual(page.complaints, []);
});

test("moved by hand, and with the keys", async () => {
  const page = await begin();
  const [a, b, c, d, e, f] = await titles(page, 0, 6);
  const [from, to] = [await lines(page).nth(1).boundingBox(), await lines(page).nth(4).boundingBox()];
  await page.mouse.move(from.x + 90, from.y + 20);
  await page.mouse.down();
  await page.mouse.move(from.x + 90, from.y + 60);
  await page.mouse.move(to.x + 90, to.y + to.height - 4, { steps: 4 });
  await page.mouse.up();
  assert.deepEqual(await queue(page), [a, c, d, e, b, f]);
  assert.equal(await at(page), 0); // to move is not to play
  await page.getByRole("listbox", { name: "Queue" }).focus();
  for (const key of ["End", "Alt+ArrowUp", "Alt+ArrowUp", "ArrowUp", "Delete"]) await page.keyboard.press(key);
  assert.deepEqual(await queue(page), [a, c, f, e, b].filter((one) => one));
  await page.keyboard.press("Home");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  assert.equal(await at(page), 1);
  assert.ok(d);
});

test("one song or several, next or last", async () => {
  const page = await begin(3);
  const [a, b, c] = await titles(page, 0, 3);
  const [x, y, z] = await titles(page, 5, 8);
  const song = (k) => page.locator(".rows .song").nth(k);
  await song(5).hover();
  await song(5).locator(".more button").click();
  await menu(page, "Play next");
  assert.deepEqual(await queue(page), [a, x, b, c]);
  await page.getByText(`“${x}” next`).waitFor();
  await song(6).locator(".cell.length").click();
  await song(7).locator(".cell.length").click({ modifiers: ["Shift"] });
  assert.equal(await page.locator(".song.chosen").count(), 2);
  await song(6).locator(".cell.length").click({ button: "right" });
  await menu(page, "Play last");
  assert.deepEqual(await queue(page), [a, x, b, c, y, z]);

  // the same with the keys alone
  await page.locator(".list").focus();
  await page.keyboard.press("Shift+ArrowDown");
  assert.equal(await page.locator(".song.chosen").count(), 3); // from the first of the two
  await page.keyboard.press("Enter");
  assert.equal((await queue(page)).length, 3);

  // an album, from its page
  await page.goto(`${made.address}#album=${await page.evaluate(() => qaudio.page.store.albums.title[4])}`);
  await page.locator(".about").waitFor();
  await page.locator(".actions").getByRole("button", { name: "More" }).click();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  assert.equal((await queue(page)).length, 3 + (await page.locator(".rows .song").count()));
  assert.deepEqual(page.complaints, []);
});

test("the menu goes away by itself, and shows a song on its album", async () => {
  const page = await made.open("#view=songs");
  const [title] = await titles(page, 3, 4);
  for (const away of [() => page.keyboard.press("Escape"), () => page.mouse.click(700, 20)]) {
    await page.locator(".rows .song").nth(3).click({ button: "right", position: { x: 200, y: 10 } });
    await page.locator(".menu").waitFor();
    await away();
    assert.equal(await page.locator(".menu").count(), 0);
  }
  await page.locator(".rows .song").nth(3).click({ button: "right", position: { x: 200, y: 10 } });
  await menu(page, "Show it on its album");
  await page.locator(".about").waitFor();
  assert.equal(await page.locator(".song.chosen .name").textContent(), title);
  assert.equal(await page.locator(".menu").count(), 0);
});

test("the queue and the place in the song are there the next time, and nothing plays by itself", async () => {
  const page = await made.open("#view=songs");
  const long = await page.evaluate(() => {
    const { store, queue } = qaudio.page;
    const row = store.order.find((row) => store.length[row] > 10);
    queue.shuffled = true;
    qaudio.page.play(store, store.order.slice(0, 40), [...store.order.slice(0, 40)].indexOf(row));
    qaudio.page.player.seek(7);
    return store.title(row);
  });
  await page.waitForFunction(() => qaudio.page.player.time > 7);
  await page.waitForTimeout(400);
  const before = await queue(page);
  await page.reload();
  await page.waitForFunction(() => qaudio.page.store.whole);
  assert.deepEqual(await queue(page), before);
  assert.equal(await page.locator(".player .name").textContent(), long);
  await page.waitForFunction(() => qaudio.page.player.time >= 7);
  assert.deepEqual(await page.evaluate(() => [qaudio.page.player.playing, qaudio.page.queue.shuffled]), [false, true]);
  await page.locator(".player").getByRole("button", { name: "Play", exact: true }).click();
  await page.waitForFunction(() => qaudio.page.player.playing && qaudio.page.player.time > 7.1);
  assert.deepEqual(page.complaints, []);
});

test("on a telephone it fills the screen", async () => {
  const page = await begin();
  await page.setViewportSize({ width: 360, height: 740 });
  assert.deepEqual(await page.locator(".coming").evaluate((one) => (({ x, y, width, height }) => [x, y, width, height])(one.getBoundingClientRect())), [0, 0, 360, 740]);
  assert.deepEqual(page.complaints, []);
});
