// A box made by another program (`tests/another_program.py`), as Caixa's will be: from its pages to the
// gallery and back again.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { pathToFileURL } from "node:url";
import { python } from "../gallery/load.mjs";
import { browserOf } from "./open.mjs";

const MAKE = `
import runpy, sys
from pathlib import Path
sys.path.insert(0, "tests")
import photo_family
folder, box = map(Path, sys.argv[1:])
photo_family.build(folder)
runpy.run_path("tests/another_program.py")["main"](folder, box)
`;

let folder;
let browser;
before(async () => {
  folder = mkdtempSync(join(tmpdir(), "qfoto-"));
  python("-c", "import sys, pathlib; pathlib.Path(sys.argv[1]).mkdir()", join(folder, "My box"));
  python("-c", MAKE, join(folder, "family"), join(folder, "My box"));
  browser = await browserOf();
});
after(async () => {
  await browser?.close();
  rmSync(folder, { recursive: true, force: true });
});

test("from a person's page to their photos, and back", async () => {
  const page = await browser.newPage({ viewport: { width: 1400, height: 800 } });
  page.setDefaultTimeout(10000);
  const complaints = [];
  page.on("pageerror", (error) => complaints.push(String(error)));
  page.on("requestfailed", (request) => complaints.push(request.url()));
  const gallery = () => page.waitForFunction(() => window.qfoto?.gallery);
  await page.goto(pathToFileURL(join(folder, "My box/index.html")).href);
  await page.getByRole("link", { name: "Ana Maria Silva" }).click();
  assert.equal(await page.title(), "Ana Maria Silva");
  assert.ok(await page.locator("img").evaluateAll((all) => all.length > 10 && all.every((one) => one.naturalWidth > 0)));

  // All of her photos: the gallery knows her by the other program's name for her.
  const many = (await page.locator("a:has(img:not(.face))").count());
  await page.getByRole("link", { name: "All photos" }).click();
  await gallery();
  assert.equal(await page.evaluate(() => qfoto.gallery.grid.rows.length), many);
  const people = page.getByRole("region", { name: "People", exact: true });
  await people.getByRole("link", { name: /^Ana Maria Silva/ }).and(page.locator('[aria-current="true"]')).waitFor();
  await people.getByRole("link", { name: "The page of Ana Maria Silva" }).click();
  assert.equal(await page.title(), "Ana Maria Silva");

  // A face leads to the photo it was cut from.
  await page.locator("a:has(.face)").first().click();
  await gallery();
  await page.locator(".detail").waitFor();
  await page.locator(".right .is-people").getByRole("link", { name: "Ana Maria Silva", exact: true }).waitFor();
  await page.keyboard.press("Escape");
  await page.locator(".detail").waitFor({ state: "hidden" });
  await page.getByRole("link", { name: "My box" }).click();
  assert.equal(await page.title(), "My box");
  assert.deepEqual(complaints, []);
});
