// The link to a photo lasts: after an edit, a move, a rename and a lost database, from the folder and
// served (D24). Other programs, Caixa first, write these links and never look at them again.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdirSync, renameSync, rmSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { PYTHON, QFOTO } from "../gallery/load.mjs";
import { library } from "./open.mjs";

let made;
let at;
let path; // the photo's, now
let fingerprint; // as it was when the photo came in: 64 characters
before(async () => {
  made = await library({ family: true });
  at = await made.serve();
  const page = await made.open();
  [path, fingerprint] = await page.evaluate(async () => {
    const { store, full } = qfoto.gallery;
    for (let row = 0; row < store.count; row++) {
      const photo = await full.of(row);
      if (/\.jpg$/i.test(photo.file_path) && !photo.converted_from && photo.cx_caption) return [photo.file_path, photo.original_sha256];
    }
  });
  assert.match(fingerprint, /^[0-9a-f]{64}$/);
  await made.tidy();
});
after(() => made?.close());
afterEach(() => made?.tidy());

const run = (program, ...words) => {
  const ran = spawnSync(program, words, { cwd: QFOTO, encoding: "utf8" });
  assert.equal(ran.status, 0, ran.stderr);
};
const qfoto_ = (command) => run(PYTHON, "-m", "qfoto", command, made.root);
const moved = (to) => {
  mkdirSync(join(made.root, to, ".."), { recursive: true });
  renameSync(join(made.root, path), join(made.root, to));
  path = to;
};

/** The link opens this very photo, in both ways, by the whole fingerprint and by its beginning. */
async function opens() {
  for (const from of [undefined, at]) {
    for (const mark of [fingerprint.slice(0, 16), fingerprint]) {
      const page = await made.open(`#photo=${mark}`, { at: from });
      await page.locator(".detail").waitFor();
      assert.equal(await page.evaluate(() => qfoto.gallery.store.path(qfoto.gallery.detail.row)), path);
      await page.waitForFunction(() => document.querySelector(".detail img")?.naturalWidth > 0);
      assert.deepEqual(page.complaints, []);
    }
  }
  await made.tidy();
}

test("the link leads to the photo as it came in", opens);

test("and after another program edited it", async () => {
  run("exiftool", "-q", "-overwrite_original", "-XMP-dc:Description=Edited elsewhere", join(made.root, path));
  qfoto_("scan");
  await opens();
  const page = await made.open(`#photo=${fingerprint}`, { viewport: { width: 1400, height: 800 } });
  await page.locator(".right .caption", { hasText: "Edited elsewhere" }).waitFor();
});

test("after it was moved", async () => {
  moved(`Our best/${path.split("/").at(-1)}`);
  qfoto_("scan");
  await opens();
});

test("after it was renamed, and edited again", async () => {
  moved("Our best/Ana & Tomás #1.jpg");
  qfoto_("scan");
  run("exiftool", "-q", "-overwrite_original", "-XMP-dc:Description=Again", join(made.root, path));
  qfoto_("scan");
  await opens();
});

test("after the database was lost and made again", async () => {
  rmSync(join(made.root, ".qfoto/data/qfoto.db"));
  qfoto_("rebuild");
  await opens();
});

test("a link to a photo that is not there says so", async () => {
  const page = await made.open("#photo=0123456789abcdef");
  await page.getByRole("alert").getByText("not in this library").waitFor();
});
