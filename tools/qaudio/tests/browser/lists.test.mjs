// Playlists in the page: found, made, ordered and saved, from a folder.
import assert from "node:assert/strict";
import { readFileSync, rmSync, writeFileSync, mkdirSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { vault } from "./open.mjs";

const KEEP = `
import sys
from pathlib import Path
from qaudio import index, playlists
from qaudio.vault import Vault
with Vault.open(Path(sys.argv[1])) as vault:
    report = playlists.keep(vault)
    assert not report.failed, report.failed
    index.write(vault)
`;
let made;
before(async () => {
  made = await vault({ recordings: 400, artists: 20 });
  const [one, two] = JSON.parse(python("-c", "import sys, json, sqlite3; print(json.dumps(sqlite3.connect(sys.argv[1]).execute(\"SELECT cx_title, name FROM cx_recording JOIN cx_credit USING (recording_id) JOIN cx_name USING (name_id) WHERE role = 'artist' AND position = 1 AND recording_id IN (5, 200) ORDER BY 1\").fetchall()))", join(made.root, ".qaudio/data/qaudio.db")));
  put("Boat.json", { title: "Boat", annotation: "For the ferry", track: [{ title: one[0], creator: one[1] }, { title: "Never Heard", creator: "Nobody" }, { title: two[0], creator: two[1] }] });
});
after(() => made?.close());
afterEach(async () => made?.tidy());

function put(name, playlist) {
  mkdirSync(join(made.root, "Playlists"), { recursive: true });
  writeFileSync(join(made.root, "Playlists", name), typeof playlist === "string" ? playlist : JSON.stringify({ playlist }));
  python("-c", KEEP, made.root);
}
const menu = (page, name) => page.getByRole("menuitem", { name, exact: true }).click();
const side = (page) => page.locator(".side .lists .entry .text").allTextContents();
const names = (page) => page.locator(".rows .song .name").allTextContents();
const song = (page, k) => page.locator(".rows .song").nth(k);
const ask = async (page, fields, button) => {
  for (const [label, value] of Object.entries(fields)) await page.getByRole("dialog").getByLabel(label).fill(value);
  await page.getByRole("dialog").getByRole("button", { name: button }).click();
};

test("a playlist of the vault: on the left, as a page, and with what is not here", async () => {
  const page = await made.open();
  assert.deepEqual(await side(page), ["Boat"]);
  await page.locator(".side").getByText("Boat").click();
  await page.locator("h1").getByText("Boat").waitFor();
  assert.equal(await page.locator(".side [aria-current] .text").textContent(), "Boat");
  assert.equal(await page.locator(".note").textContent(), "For the ferry");
  assert.equal((await names(page)).length, 2);
  assert.deepEqual(await page.locator(".lost li").allTextContents(), ["Never Heard · Nobody×"]);
  await page.getByRole("combobox", { name: "Search" }).fill("boat");
  await page.getByRole("option", { name: /Boat/ }).first().click();
  await page.locator("h1").getByText("Boat").waitFor();
  assert.deepEqual(page.complaints, []);
});

test("made from songs, ordered, and saved as a file that the vault then has", async () => {
  const page = await made.open("#view=songs");
  await song(page, 0).locator(".cell.length").click();
  await song(page, 3).locator(".cell.length").click({ modifiers: ["Shift"] });
  await song(page, 1).locator(".cell.length").click({ button: "right" });
  await menu(page, "Add to a playlist …");
  await menu(page, "New playlist …");
  await ask(page, { Name: "Harbour" }, "Save");
  await page.getByText("“Harbour” is a playlist now.").waitFor();
  assert.deepEqual(await side(page), ["Boat", "Harbour"]);
  await song(page, 6).locator(".cell.length").click({ button: "right" });
  await menu(page, "Add to a playlist …");
  await menu(page, "Harbour");
  await page.locator(".side").getByText("Harbour").click();
  await page.locator(".unsaved").waitFor();
  const before = await names(page);
  assert.equal(before.length, 5);
  const [a, b, c, d, e] = before;

  // by hand, and with the keys
  const [from, to] = [await song(page, 0).boundingBox(), await song(page, 2).boundingBox()];
  await page.mouse.move(from.x + 200, from.y + 20);
  await page.mouse.down();
  await page.mouse.move(from.x + 200, from.y + 50);
  await page.mouse.move(to.x + 200, to.y + 38, { steps: 4 });
  await page.mouse.up();
  assert.deepEqual(await names(page), [b, c, a, d, e]);
  await page.locator(".list").focus();
  await page.keyboard.press("Alt+ArrowDown");
  await page.keyboard.press("Alt+ArrowDown");
  assert.deepEqual(await names(page), [b, c, d, e, a]);
  await page.keyboard.press("Home");
  await page.keyboard.press("Delete");
  assert.deepEqual(await names(page), [c, d, e, a]);

  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Save it as a file" }).click()]);
  assert.equal(download.suggestedFilename(), "Harbour.json");
  put("Harbour.json", readFileSync(await download.path(), "utf8"));
  await page.reload();
  await page.waitForFunction(() => qaudio.page.store.lists);
  assert.deepEqual(await names(page), [c, d, e, a]);
  assert.equal(await page.locator(".unsaved").count(), 0); // it is the vault's now
  assert.deepEqual(await page.evaluate(() => qaudio.page.store.lists.own), []);
  assert.deepEqual(page.complaints, []);
});

test("one of the vault is changed here, renamed as a copy, and as it was again", async () => {
  const page = await made.open("#playlist=Boat");
  const before = await names(page);
  await page.locator(".lost li").hover();
  await page.getByRole("button", { name: "Remove Never Heard · Nobody" }).click();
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
  await page.locator(".actions").getByRole("button", { name: "Save" }).click();
  await ask(page, { Name: "Seventies" }, "Save");
  await page.locator(".unsaved").waitFor();
  const many = await page.evaluate(() => qaudio.page.store.search.find(qaudio.query.parse("year:1970..1979")).length);
  assert.equal(await page.locator(".list").getAttribute("aria-rowcount"), String(many));
  await page.goto(`${made.address}#q=${encodeURIComponent("playlist:Seventies year:1975")}`);
  await page.locator(".list").waitFor();
  const own = await page.evaluate(() => qaudio.page.store.search.find(qaudio.query.parse("year:1975")).length);
  assert.equal(await page.locator(".list").getAttribute("aria-rowcount"), String(own));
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
  put("Wrong.json", { title: "Wrong", extension: { "https://github.com/tonyknight/qaudio": [{ query: "nobody:knows" }] } });
  const page = await made.open("#view=playlists");
  const wrong = page.locator(".tile", { hasText: "Wrong" });
  assert.match(await wrong.textContent(), /Its search cannot be read/);
  assert.match(await page.locator(".tile", { hasText: "Boat" }).textContent(), /2 songs/);
  await wrong.click();
  await page.getByRole("heading", { name: "Wrong", level: 1 }).waitFor();
  assert.match(await page.getByRole("alert").textContent(), /cannot be read.*nobody.*Wrong\.json/);
  assert.equal(await page.evaluate(() => qaudio.page.store.search.find(qaudio.query.parse("playlist:Wrong")).length), 0);
  assert.deepEqual(page.complaints, []);
  rmSync(join(made.root, "Playlists", "Wrong.json"));
  python("-c", KEEP, made.root);
});

test("the queue is saved as one", async () => {
  const page = await made.open("#view=songs");
  await page.evaluate(() => (qaudio.page.play(qaudio.page.store, qaudio.page.store.order.slice(0, 7)), qaudio.page.toggle(), qaudio.page.toggleQueue(true)));
  await page.locator(".coming").getByRole("button", { name: "Save", exact: true }).click();
  await ask(page, { Name: "This evening" }, "Save");
  await page.getByText("“This evening” is a playlist now.").waitFor();
  assert.equal(await page.evaluate(() => qaudio.page.store.lists.named("This evening").items.length), 7);
});
