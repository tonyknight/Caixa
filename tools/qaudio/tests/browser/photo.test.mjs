// A photo for an artist, in the served page: dropped onto them, or chosen.
import assert from "node:assert/strict";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { serve, vault } from "./open.mjs";

let made, served;
const files = {};
before(async () => {
  made = await vault({ recordings: 300, artists: 40 });
  served = await serve(made.root);
  for (const [name, colour] of [["red", "#c02020"], ["blue", "#2040c0"]]) {
    files[name] = join(made.root, "..", `${name}.png`);
    python("-c", "import sys\nfrom PIL import Image\nImage.new('RGB', (400, 300), sys.argv[2]).save(sys.argv[1])", files[name], colour);
  }
  files.text = join(made.root, "..", "words.txt");
  writeFileSync(files.text, "no picture");
});
after(async () => {
  await served?.stop();
  await made?.close();
});
afterEach(() => made?.tidy());

/** What a person drags onto something: files, or the address of a picture elsewhere. Whether the page took it, and how it looked. */
const drop = async (page, target, { file, link }) => {
  const content = file && readFileSync(file).toString("base64");
  return target.evaluate((element, { content, name, link }) => {
    const data = new DataTransfer();
    if (content) data.items.add(new File([Uint8Array.from(atob(content), (one) => one.charCodeAt(0))], name, { type: name.endsWith(".png") ? "image/png" : "text/plain" }));
    if (link) data.setData("text/uri-list", link);
    const send = (kind) => !element.dispatchEvent(new DragEvent(kind, { bubbles: true, cancelable: true, dataTransfer: data }));
    const taken = send("dragover");
    const marked = Boolean(document.querySelector(".dropping"));
    send("drop");
    return { taken, marked, after: Boolean(document.querySelector(".dropping")) };
  }, { content, name: file && file.split("/").at(-1), link });
};
const told = (page, text) => page.locator(".notes", { hasText: text }).waitFor();
const names = (page) => page.evaluate(() => [...qaudio.page.store.centred()].slice(0, 4).map((name) => qaudio.page.store.names.name[name]));
const own = (page, name) => page.evaluate((name) => qaudio.page.store.names.picture.get(qaudio.page.store.named(name)), name);

test("a picture dropped onto an artist is their photo, there and in the vault", async () => {
  const page = await made.open("#view=artists", { at: served.address });
  const [first] = await names(page);
  const tile = page.locator(".tile.person").first();
  assert.deepEqual(await drop(page, tile, { file: files.red }), { taken: true, marked: true, after: false });
  await told(page, `“${first}” has a new photo.`);
  assert.match(await tile.locator("img.portrait").getAttribute("src"), new RegExp(`${await own(page, first)}-s.jpg$`));
  assert.ok(existsSync(join(made.root, first, "artist.png")));
  // Another one only takes its place when that is meant.
  const before = await own(page, first);
  await drop(page, tile, { file: files.blue });
  await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();
  assert.equal(await own(page, first), before);
  await drop(page, tile, { file: files.blue });
  await page.getByRole("dialog").getByRole("button", { name: "Replace it" }).click();
  await page.waitForFunction(([name, before]) => qaudio.page.store.names.picture.get(qaudio.page.store.named(name)) !== before, [first, before]);
  assert.deepEqual(readFileSync(join(made.root, first, "artist.png")), readFileSync(files.blue));
  await page.reload();
  await page.locator(".tile.person img.portrait").first().waitFor(); // (it is on the page for good)
  assert.deepEqual(page.complaints, []);
});

test("on their own page, by the button, the menu, or dropped", async () => {
  const page = await made.open("", { at: served.address });
  const [, second, third] = await names(page);
  await page.evaluate((artist) => qaudio.page.go(qaudio.page.store, { artist }), second);
  const [chooser] = await Promise.all([page.waitForEvent("filechooser"), page.getByRole("button", { name: `Add a photo of ${second}` }).press("Enter")]);
  await chooser.setFiles(files.red);
  await page.locator("header.about img.large.portrait").waitFor();
  await page.getByRole("button", { name: `Change the photo of ${second}` }).waitFor();
  assert.equal(await page.locator("input[type=file]").count(), 0);
  await page.evaluate((artist) => qaudio.page.go(qaudio.page.store, { artist }), third);
  await page.getByRole("heading", { level: 1, name: third }).waitFor();
  await page.locator("header.about").getByRole("button", { name: "More" }).click();
  const [other] = await Promise.all([page.waitForEvent("filechooser"), page.getByRole("menuitem", { name: "Photo …" }).click()]);
  await other.setFiles(files.blue);
  await page.locator("header.about img.large.portrait").waitFor();
  assert.deepEqual(page.complaints, []);
});

test("what is no picture, or misses, changes nothing and leaves the page as it is", async () => {
  const page = await made.open("#view=artists", { at: served.address });
  const last = page.locator(".tile.person").nth(3);
  const [, , , fourth] = await names(page);
  await drop(page, last, { file: files.text });
  await told(page, "This file cannot be read as a picture.");
  await drop(page, last, { link: "https://pictures.example/one.jpg" });
  await told(page, "Save the picture as a file, and drop that.");
  assert.equal(await own(page, fourth), undefined);
  assert.deepEqual(await drop(page, page.locator(".player"), { file: files.red }), { taken: true, marked: false, after: false });
  // A link of the page that is dragged is no picture.
  await last.dispatchEvent("dragstart");
  assert.equal((await drop(page, last, { link: "https://pictures.example/one.jpg" })).taken, false);
  // One that is too large is not even sent.
  await page.evaluate(() => (Object.defineProperty(File.prototype, "size", { get: () => 21 * 1024 * 1024 }), document.dispatchEvent(new Event("dragend"))));
  await drop(page, last, { file: files.red });
  await told(page, "20 MB is the most");
  assert.equal(await own(page, fourth), undefined);
  assert.deepEqual(page.complaints.filter((said) => !said.includes("409")), []);
});

test("from the list of what is missing: they stay in their place until it is opened again", async () => {
  const page = await made.open("#view=missing", { at: served.address });
  await page.locator(".giving").first().waitFor();
  const many = () => page.locator("header.top p").textContent().then(parseFloat);
  const before = await many();
  const [button, name] = [page.getByRole("button", { name: /^Add a photo of/ }).first(), await page.locator(".tile .name").first().textContent()];
  const [chooser] = await Promise.all([page.waitForEvent("filechooser"), button.click()]);
  await chooser.setFiles(files.red);
  await told(page, `“${name}” has a new photo.`);
  assert.equal(await many(), before - 1);
  assert.equal(await page.locator(".tile .name").first().textContent(), name);
  await page.locator(".tile img.portrait").first().waitFor();
  await page.locator(".side").getByRole("link", { name: "Artists" }).click();
  await page.getByRole("heading", { level: 1, name: "Artists" }).waitFor();
  await page.goBack();
  await page.locator(".giving").first().waitFor();
  assert.equal(await many(), before - 1);
  assert.notEqual(await page.locator(".tile .name").first().textContent(), name);
  assert.deepEqual(page.complaints, []);
});

test("from its folder, the page offers none of it", async () => {
  const page = await made.open("#view=artists");
  await page.locator(".tile.person").nth(3).click();
  await page.locator("header.about").waitFor();
  assert.equal(await page.getByRole("button", { name: /photo/ }).count(), 0);
  assert.equal((await drop(page, page.locator("header.about .picture"), { file: files.red })).taken, false);
});
