// Playlists in the page: found, made, ordered and saved, from a folder.
import assert from "node:assert/strict";
import { readFileSync, rmSync } from "node:fs";
import { after, afterEach, before, test } from "node:test";
import { join } from "node:path";
import { put, shows, vault } from "./open.mjs";

let made;
before(async () => {
  made = await vault({ videos: 300 });
  const page = await made.open();
  const [one, two] = await page.evaluate(() => [5, 200].map((k) => {
    const { store } = qvideo.page;
    const row = store.order[k];
    return { title: store.title(row), creator: store.names.name[store.who(row, "artist")[0]] };
  }));
  put(made.root, "Boat.json", { title: "Boat", annotation: "For the ferry", track: [one, { title: "Never Seen", creator: "Nobody" }, two] });
  await made.tidy();
});
after(() => made?.close());
afterEach(() => made?.tidy());

const menu = (page, name) => page.getByRole("menuitem", { name, exact: true }).click();
const side = (page) => page.locator(".side .lists .entry .text").allTextContents();
const names = (page) => page.evaluate(() => [...qvideo.page.store.lists.rows(qvideo.page.store.lists.named(qvideo.page.state.playlist))].map((row) => qvideo.page.store.title(row)));
const line = (page, k) => page.locator(".lines .entry-line").nth(k);
const ask = async (page, fields, button) => {
  for (const [label, value] of Object.entries(fields)) await page.getByRole("dialog").getByLabel(label).fill(value);
  await page.getByRole("dialog").getByRole("button", { name: button }).click();
};

test("a playlist of the vault: on the left, as a page, and with what is not here", async () => {
  const page = await made.open();
  assert.deepEqual(await side(page), ["Boat"]);
  assert.equal(await page.locator(".side .entry", { hasText: "Playlists" }).locator(".many").textContent(), "1");
  await page.locator(".side").getByText("Boat").click();
  await shows(page, "Boat");
  assert.equal(await page.locator(".side [aria-current] .text").textContent(), "Boat");
  assert.equal(await page.locator(".note").textContent(), "For the ferry");
  assert.equal(await line(page, 1).locator(".nth").textContent(), "2");
  assert.equal(await page.locator(".lines .entry-line").count(), 2);
  assert.deepEqual(await page.locator(".lost li").allTextContents(), ["Never Seen · Nobody×"]);
  await line(page, 1).click(); // it plays, in the order of the playlist
  await page.waitForFunction(() => qvideo.page.player.playing);
  assert.deepEqual(await page.evaluate(() => [qvideo.page.queue.size, qvideo.page.queue.at]), [2, 1]);
  await page.getByRole("combobox", { name: "Search" }).fill("boat");
  await page.getByRole("option", { name: /Boat/ }).first().click();
  await shows(page, "Boat");
  assert.equal(await page.locator(".lines .playing").count(), 1);
  assert.deepEqual(page.complaints, []);
});

test("made from videos, ordered, and saved as a file that the vault then has", async () => {
  const page = await made.open("#view=videos");
  const clip = (k) => page.locator(".clip").nth(k);
  const title = (k) => page.evaluate((k) => qvideo.page.store.title(qvideo.page.store.order[k]), k);
  const [a, b, c, d] = await Promise.all([0, 1, 2, 3].map(title));
  await clip(0).locator("a").click({ button: "right" });
  await menu(page, "Add to a playlist …");
  await menu(page, "New playlist …");
  await ask(page, { Name: "Harbour" }, "Save");
  await page.getByText("“Harbour” is a playlist now.").waitFor();
  assert.deepEqual(await side(page), ["Boat", "Harbour"]);
  for (const k of [1, 2, 3, 0]) {
    await clip(k).locator("a").click({ button: "right" });
    await menu(page, "Add to a playlist …");
    await menu(page, "Harbour");
  }
  await page.getByText(`“${a}” is on “Harbour” already.`).waitFor();
  await page.locator(".side").getByText("Harbour").click();
  await page.locator(".unsaved").waitFor();
  assert.deepEqual(await names(page), [a, b, c, d]);

  // by hand, and with the keys
  const [from, to] = [await line(page, 0).boundingBox(), await line(page, 2).boundingBox()];
  await page.mouse.move(from.x + 260, from.y + 20);
  await page.mouse.down();
  await page.mouse.move(from.x + 260, from.y + 60);
  await page.mouse.move(to.x + 260, to.y + 70, { steps: 4 });
  await page.mouse.up();
  assert.deepEqual(await names(page), [b, c, a, d]);
  await page.getByRole("listbox", { name: "Harbour" }).focus();
  await page.keyboard.press("End");
  await page.keyboard.press("Alt+ArrowUp");
  await page.keyboard.press("Alt+ArrowUp");
  assert.deepEqual(await names(page), [b, d, c, a]);
  await page.keyboard.press("Home");
  await page.keyboard.press("Delete");
  assert.deepEqual(await names(page), [d, c, a]);
  await line(page, 1).hover();
  await line(page, 1).getByRole("button", { name: "Take off" }).click();
  assert.deepEqual(await names(page), [d, a]);
  assert.equal(await page.evaluate(() => qvideo.page.queue.size), 0);

  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Save it as a file" }).click()]);
  assert.equal(download.suggestedFilename(), "Harbour.json");
  put(made.root, "Harbour.json", readFileSync(await download.path(), "utf8"));
  await page.reload();
  await page.waitForFunction(() => window.qvideo?.page?.store.whole);
  assert.deepEqual(await names(page), [d, a]);
  assert.equal(await page.locator(".unsaved").count(), 0); // it is the vault's now
  assert.deepEqual(await page.evaluate(() => qvideo.page.store.lists.own), []);
  assert.deepEqual(page.complaints, []);
});

test("one of the vault is changed here, and as it was again", async () => {
  const page = await made.open("#playlist=Boat");
  const before = await names(page);
  await page.locator(".lost li").hover();
  await page.getByRole("button", { name: "Take off Never Seen · Nobody" }).click();
  await page.getByText("Changed in this browser only.").waitFor();
  assert.equal(await page.locator(".lost").count(), 0);
  await page.locator(".actions").getByRole("button", { name: "More" }).click();
  await menu(page, "Name and note …");
  await ask(page, { Note: "Another note" }, "Save");
  await page.locator(".note").getByText("Another note").waitFor();
  await page.locator(".actions").getByRole("button", { name: "More" }).click();
  await menu(page, "Undo the changes …");
  await ask(page, {}, "Undo");
  await page.locator(".note").getByText("For the ferry").waitFor();
  assert.deepEqual(await names(page), before);
  assert.equal(await page.locator(".lost li").count(), 1);
});

test("a search is a playlist that keeps itself up to date", async () => {
  const page = await made.open("#q=year:1970..1979");
  await page.locator(".actions").getByRole("button", { name: "Playlist", exact: true }).click();
  await ask(page, { Name: "Seventies" }, "Save");
  await page.locator(".unsaved").waitFor();
  const many = await page.evaluate(() => qvideo.page.store.search.find(qvideo.query.parse("year:1970..1979")).length);
  assert.equal((await names(page)).length, many);
  assert.equal(await page.locator(".side [data-list=Seventies] .many").textContent(), String(many));
  assert.equal(await page.locator(".lines .gone").count(), 0);
  // all of them, and gone
  await page.goto(`${made.address}#view=playlists`);
  await page.locator(".tile").getByText("Seventies").click();
  await page.locator(".actions").getByRole("button", { name: "More" }).click();
  await menu(page, "Delete …");
  await ask(page, {}, "Delete");
  await page.waitForFunction(() => location.hash === "#view=playlists");
  assert.ok(!(await side(page)).includes("Seventies"));
  assert.deepEqual(page.complaints, []);
});

test("one whose search cannot be read says so, and the others are there", async () => {
  put(made.root, "Wrong.json", { title: "Wrong", extension: { "https://github.com/tonyknight/qvideo": [{ query: "nobody:knows" }] } });
  const page = await made.open("#view=playlists");
  const wrong = page.locator(".tile", { hasText: "Wrong" });
  assert.match(await wrong.textContent(), /Its search cannot be read/);
  assert.match(await page.locator(".tile", { hasText: "Boat" }).textContent(), /2 videos/);
  await wrong.click();
  await shows(page, "Wrong");
  assert.match(await page.getByRole("alert").textContent(), /cannot be read.*nobody.*Wrong\.json/);
  assert.deepEqual(page.complaints, []);
  rmSync(join(made.root, "Playlists", "Wrong.json"));
  put(made.root);
});

test("the queue is saved as one", async () => {
  const page = await made.open("#view=videos");
  await page.evaluate(() => (qvideo.page.play(qvideo.page.store, qvideo.page.store.order.slice(0, 7)), qvideo.page.toggle(), qvideo.page.toggleQueue(true)));
  await page.locator(".coming").getByRole("button", { name: "Save", exact: true }).click();
  await ask(page, { Name: "This evening" }, "Save");
  await page.getByText("“This evening” is a playlist now.").waitFor();
  assert.equal(await page.evaluate(() => qvideo.page.store.lists.named("This evening").items.length), 7);
});
