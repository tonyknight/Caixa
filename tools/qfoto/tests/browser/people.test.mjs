// The people file in the gallery: one person under many names, their page, and the way back.
import assert from "node:assert/strict";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { python } from "../gallery/load.mjs";
import { library } from "./open.mjs";

const WIDE = { viewport: { width: 1300, height: 800 } };
const FILE = `
people_version: 1
back: { name: Caixa, link: ../start page.html }
people:
  - name: Ana Maria Silva
    names: [Ana Silva]
    link: ../people/ana.html
  - name: Rosa
    link: https://example.org/rosa
  - name: Tomás Costa
    names: [Tomás]
`;
const SCAN = `
import sys
from qfoto import scan
from qfoto.library import Library
with Library.open(sys.argv[1]) as library:
    scan.scan(library)
`;

let made;
let without; // the people as the photos have them
before(async () => {
  made = await library({ family: true });
  const page = await made.open("", WIDE);
  without = await listed(page);
  assert.equal(await page.locator("a.back, a.beside").count(), 0);
  writeFileSync(join(made.root, ".qfoto/people.yaml"), FILE);
  python("-c", SCAN, made.root);
  const outside = dirname(made.root);
  mkdirSync(join(outside, "people"));
  for (const name of ["start page.html", "people/ana.html"]) writeFileSync(join(outside, name), `<title>${name}</title>`);
});
after(() => made?.close());
afterEach(() => made?.tidy());

const section = (page) => page.getByRole("region", { name: "People", exact: true });
async function listed(page) {
  await section(page).waitFor();
  return section(page).evaluate((one) => [...one.querySelectorAll(".entry")].map((entry) => `${entry.querySelector(".name").textContent} ${entry.querySelector(".n").textContent}`));
}

test("one entry for a person, by the name to show", async () => {
  const page = await made.open("", WIDE);
  const renamed = without.map((one) => one.replace("Ana Silva", "Ana Maria Silva").replace("Tomás", "Tomás Costa"));
  assert.deepEqual((await listed(page)).sort(), renamed.sort());
  await section(page).getByRole("link", { name: /^Ana Maria Silva/ }).first().click();
  const n = Number(without.find((one) => one.startsWith("Ana Silva")).match(/\d+$/)[0]);
  await page.waitForFunction((n) => qfoto.gallery.state.q === 'person:"Ana Maria Silva"' && qfoto.gallery.grid.rows.length === n, n);
  await page.evaluate(() => qfoto.gallery.go({ q: 'person:"ana silva"' })); // the same, by another name
  await page.waitForFunction(() => document.querySelector('.left [aria-current="true"] .name')?.textContent === "Ana Maria Silva");
  await page.mouse.click(400, 150);
  const right = page.locator(".right .is-people");
  const name = right.getByRole("link", { name: "Ana Maria Silva", exact: true });
  await name.waitFor();
  assert.match(await name.getAttribute("title"), /\(here as Ana Silva\)$/);
  assert.deepEqual(page.complaints, []);
});

test("a person's page and the way back, from the folder", async () => {
  const page = await made.open("", WIDE);
  const entry = section(page).getByRole("link", { name: "The page of Ana Maria Silva" });
  assert.equal(await entry.evaluate((one) => getComputedStyle(one).opacity), "0");
  await section(page).getByRole("link", { name: /^Ana Maria Silva/ }).first().hover();
  assert.equal(await entry.evaluate((one) => getComputedStyle(one).opacity), "1");
  await entry.click();
  await page.waitForURL(/people\/ana\.html$/);
  assert.equal(await page.title(), "people/ana.html");
  await page.goBack();
  await page.waitForFunction(() => window.qfoto?.gallery);
  assert.equal(await section(page).getByRole("link", { name: "The page of Rosa" }).getAttribute("href"), "https://example.org/rosa");
  assert.equal(await section(page).getByRole("link", { name: /The page of Tomás/ }).count(), 0);
  const back = page.getByRole("link", { name: "Caixa" });
  assert.equal(await back.getAttribute("title"), "Back to Caixa");
  await back.click();
  await page.waitForURL(/start%20page\.html$/);
});

test("served, only what can be reached is offered", async () => {
  const at = await made.serve();
  const page = await made.open("", { at, ...WIDE });
  await listed(page);
  assert.equal(await page.locator("a.back").count(), 0);
  assert.deepEqual(await page.locator(".left a.beside").evaluateAll((all) => all.map((one) => one.href)), ["https://example.org/rosa"]);
  assert.deepEqual(page.complaints, []);
});

test("without the file, all is as before", async () => {
  rmSync(join(made.root, ".qfoto/people.yaml"));
  python("-c", SCAN, made.root);
  const page = await made.open("", WIDE);
  assert.deepEqual(await listed(page), without);
  assert.equal(await page.locator("a.back, .left a.beside").count(), 0);
  assert.deepEqual(page.complaints, []);
});
