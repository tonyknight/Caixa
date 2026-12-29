// People and subjects: their pages, what needs an answer, the way back, and being found by any name.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { shows, vault } from "./open.mjs";

// The first person gets another name, a page elsewhere and a way back. Some videos have no date.
const WRITE = `
import json, sys
from pathlib import Path
from qvideo import tags
from qvideo.scan import heed
from qvideo.vault import Vault
with Vault.open(Path(sys.argv[1])) as vault:
    ask = vault.database.execute
    with vault.database:
        ask("DELETE FROM cx_video_tag WHERE spelling IN (SELECT tag FROM cx_tag WHERE kind IS NULL) AND video_id % 2")
        kinds = {kind: [name for name, in ask("SELECT tag FROM cx_tag WHERE kind IS ? ORDER BY (SELECT count(*) FROM cx_video_tag t WHERE t.tag_id = cx_tag.tag_id) DESC", (kind,))] for kind in ("person", "subject", None)}
        ask("UPDATE cx_video_tag SET said_as = (SELECT kind FROM cx_tag t WHERE t.tag_id = cx_video_tag.tag_id)")
    ana, other = kinds["person"][:2]
    tags.write_people(vault.folder / tags.PEOPLE, [tags.Person(ana, ("Aninhas", "A. do Mar"), "People/ana.html")], tags.Back("The box", "Box.html"))
    (vault.root / "Box.html").write_text("<h1>The box</h1>")
    assert heed(vault)
    videos = ask("SELECT count(DISTINCT video_id) FROM cx_video_tag JOIN cx_tag USING (tag_id) WHERE tag = ?", (ana,)).fetchone()[0]
    undated, = ask("SELECT count(*) FROM cx_video WHERE cx_date IS NULL").fetchone()
    waiting = tags.waiting(vault.database)
    print(json.dumps([ana, videos, kinds["subject"][0], [one[0] for one in waiting], undated, str(vault.root)]))
`;

let [home, ana, many, subject, waiting, undated, folder] = [];
before(async () => {
  home = await vault({ purpose: "home" });
  [ana, many, subject, waiting, undated, folder] = JSON.parse(python("-c", WRITE, home.root));
  assert.ok(waiting.length && undated);
});
after(() => home?.close());
afterEach(async () => home?.tidy());

const count = (many, [one, several] = ["video", "videos"]) => `${many} ${many === 1 ? one : several}`;

test("a person has a page: their videos by year, their other names, and a page elsewhere", async () => {
  const page = await home.open("#view=people", { viewport: { width: 1280, height: 6000 } }); // (only what is in sight is drawn)
  const tile = page.locator(".tile.person", { hasText: ana });
  assert.equal(await tile.locator(".more").textContent(), count(many));
  await tile.click();
  await shows(page, ana);
  assert.match(page.url(), /#person=/);
  const head = await page.locator(".about p").allTextContents();
  assert.equal(head[0], "Person");
  assert.equal(head[1], "Also Aninhas, A. do Mar");
  assert.ok(head[2].startsWith(count(many)));
  const elsewhere = page.locator(".elsewhere a");
  assert.equal(await elsewhere.textContent(), `${ana} in The box`);
  assert.match(await elsewhere.getAttribute("href"), /People\/ana\.html$/);
  const years = await page.evaluate((ana) => {
    const { store } = qvideo.page;
    return [...new Set(Array.from(store.withTag.of(store.tagNamed(ana)), (row) => Math.floor(store.date[row] / 10000)))];
  }, ana);
  const heads = await page.locator(".grid h2 a").allTextContents();
  assert.ok(heads.length > 0);
  assert.deepEqual(heads, years.slice(0, heads.length).map((year) => (year ? String(year) : "Without a date")));
  // Her own name is not said beneath each.
  assert.equal((await page.locator(".clip").allTextContents()).filter((one) => one.includes(ana)).length, 0);
  await page.getByRole("button", { name: "Play", exact: true }).first().click();
  await page.waitForFunction(() => qvideo.page.player.playing);
  assert.equal(await page.evaluate(() => qvideo.page.queue.size), many);
  assert.deepEqual(page.complaints, []);
});

test("she is found by any of her names", async () => {
  const page = await home.open("#person=aninhas");
  await shows(page, ana);
  for (const query of ["with:Aninhas", 'with:"a do mar"', "aninhas", `tag:"${ana}"`]) {
    await page.goto(`${home.address}#q=${encodeURIComponent(query)}`);
    await page.locator(".top p.quiet", { hasText: `${many} video` }).waitFor();
  }
  await page.goto(home.address); // (what is in the box already is not suggested again)
  await shows(page, "Home Videos");
  await page.getByRole("combobox").fill("anin");
  await page.getByRole("option", { name: ana }).first().click();
  await shows(page, ana);
  await page.goto(`${home.address}#person=Somebody+Else`);
  await page.getByText("“Somebody Else” is not here.").waitFor();
  assert.deepEqual(page.complaints, []);
});

test("a subject has a page too, and every tag of a video leads to its own", async () => {
  const page = await home.open("#view=subjects");
  await page.locator(".tile", { hasText: subject }).first().click();
  await shows(page, subject);
  assert.match(page.url(), /#subject=/);
  assert.equal(await page.locator(".about p").first().textContent(), "Subject");
  await page.locator(".clip a").first().click();
  await page.locator(".top.watched").getByRole("link", { name: subject }).click();
  await shows(page, subject);
  assert.deepEqual(page.complaints, []);
});

test("what needs an answer: new tags, and what has no date", async () => {
  const page = await home.open();
  await page.locator(".figure", { hasText: "To answer" }).getByText(count(waiting.length, ["tag", "tags"])).waitFor();
  await page.locator(".side").getByRole("link", { name: `To answer ${waiting.length + undated}`, exact: true }).click();
  await shows(page, "What needs an answer");
  assert.equal(await page.locator(".side [aria-current] .text").textContent(), "To answer");
  assert.deepEqual(await page.locator(".tile .name").allTextContents(), waiting);
  assert.deepEqual(await page.locator(".note code").allTextContents(), [`qvideo tags '${folder}'`, "(2004-07-04)", "(2004-07)", "(2004)", `qvideo scan '${folder}'`]);
  await page.locator(".tile").first().click();
  await shows(page, waiting[0]);
  assert.equal(await page.locator(".about p").first().textContent(), "Tag");
  await page.locator(".about").getByRole("link", { name: "What needs an answer" }).click();
  await shows(page, "What needs an answer");
  assert.deepEqual(page.complaints, []);
});

test("the way back stands above everything", async () => {
  const page = await home.open();
  const back = page.locator(".side").getByRole("link", { name: "The box", exact: true });
  await back.click();
  await page.locator("h1", { hasText: "The box" }).waitFor();
});
