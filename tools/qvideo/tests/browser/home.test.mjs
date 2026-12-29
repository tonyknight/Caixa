// The pages of a vault of home videos: years, days, and this day in other years.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { shows, vault } from "./open.mjs";

// Forty days of 2007, most of them with one or two videos; and four more years with videos of 4 July.
const DAYS = `
import sys
from pathlib import Path
from qvideo import index
from qvideo.vault import Vault
days = [f"2007-{1 + k // 4:02}-{3 + 7 * (k % 4):02}" for k in range(40)]
many = [day for k, day in enumerate(days) for _ in range([1, 2, 1, 6, 1, 1, 1, 9][k % 8])] + [f"{year}-07-04" for year in (1999, 2003, 2003, 2010, 2011, 2011, 2011)]
with Vault.open(Path(sys.argv[1])) as vault, vault.database as database:
    videos = [one for (one,) in database.execute("SELECT video_id FROM cx_video ORDER BY video_id LIMIT ?", (len(many),))]
    database.execute("UPDATE cx_video SET cx_date = '2015-08' || substr(cx_date, 8) WHERE cx_date LIKE '%-07-04'")
    database.execute("UPDATE cx_video SET cx_date = '2015' || substr(cx_date, 5) WHERE cx_date LIKE '2007%'")
    database.executemany("UPDATE cx_video SET cx_date = ? WHERE video_id = ?", zip(many, videos))
with Vault.open(Path(sys.argv[1])) as vault:
    index.write(vault)
`;

let home;
before(async () => {
  home = await vault({ purpose: "home" });
  python("-c", DAYS, home.root);
});
after(() => home?.close());
afterEach(async () => home?.tidy());

/** What stands on the screen: each heading with how many stills are beneath it, and whether another stands beside it. */
const drawn = (page) =>
  page.locator(".grid").evaluate((grid) => {
    const boxes = [...grid.querySelectorAll("h2")].map((one) => ({ title: one.querySelector("a").textContent, ...one.getBoundingClientRect().toJSON() }));
    const clips = [...grid.querySelectorAll(".clip")].map((one) => one.getBoundingClientRect());
    return boxes.map(({ title, left, right, top }) => {
      const below = boxes.filter((one) => one.top > top + 1).reduce((least, one) => Math.min(least, one.top), Infinity);
      return { title, beside: boxes.some((one) => one.left !== left && Math.abs(one.top - top) < 1), clips: clips.filter((one) => one.top > top && one.top < below && one.left >= left - 1 && one.right <= right + 1).length };
    });
  });

test("a year shows its days, and those with few videos beside each other", async () => {
  const page = await home.open();
  const days = await page.evaluate(() => {
    const { date, start } = qvideo.page.store.days;
    return date.flatMap((day, k) => (Math.floor(day / 10000) === 2007 ? [[qvideo.day(day), start[k + 1] - start[k]]] : []));
  });
  await page.goto(`${home.address}#year=2007`);
  await shows(page, "2007");
  const seen = await drawn(page);
  assert.ok(seen.length > 5 && seen.some((one) => one.beside));
  // Every day in its order, each with all of its videos beneath it. (The last lines are not drawn as a whole.)
  assert.deepEqual(seen.slice(0, -3).map(({ title, clips }) => [title, clips]), days.slice(0, seen.length - 3));
  // One after the other, also for whoever listens to it.
  const order = await page.locator(".grid .clip").evaluateAll((all) => all.map((one) => Number(one.dataset.at)));
  assert.deepEqual(order, order.map((_, k) => order[0] + k));
  // The month of each day is one that can be jumped to.
  const months = page.locator(".jumps button");
  assert.equal(await page.locator(".jumps").getAttribute("aria-label"), "Jump to a month");
  const last = await months.last().getAttribute("aria-label");
  assert.equal(last, days.at(-1)[0].split(" ")[1]);
  const second = await months.nth(1).getAttribute("aria-label");
  await months.nth(1).click();
  const first = days.find(([day]) => day.includes(second))[0];
  await page.waitForFunction((first) => [...document.querySelectorAll(".grid h2 a")].some((one) => one.textContent === first && Math.abs(one.closest("h2").getBoundingClientRect().top - document.querySelector(".middle").getBoundingClientRect().top) < 3), first);
  assert.deepEqual(page.complaints, []);
});

test("a day shows its videos in their order, and all of it is played", async () => {
  const page = await home.open();
  const day = await page.evaluate(() => {
    const { date, start } = qvideo.page.store.days;
    const k = date.findIndex((day, k) => day && start[k + 1] - start[k] > 2);
    return qvideo.dayAsText(date[k]);
  });
  await page.goto(`${home.address}#day=${day}`);
  await page.locator("h1").getByText(day.slice(0, 4)).waitFor();
  const times = await page.evaluate((day) => Array.from(qvideo.page.store.between(...Array(2).fill(Number(day.replaceAll("-", "")))), (row) => qvideo.page.store.time[row]), day);
  assert.ok(times.length > 2);
  assert.deepEqual(times, times.toSorted((a, b) => a - b));
  await page.getByRole("button", { name: "Play", exact: true }).first().click();
  await page.waitForFunction(() => qvideo.page.player.playing);
  assert.equal(await page.evaluate(() => qvideo.page.queue.size), times.length);
  assert.deepEqual(page.complaints, []);
});

test("this day in other years", async () => {
  const page = await home.open();
  const [title, days] = ["4 July", [[2011, 3], [2010, 1], [2003, 2], [1999, 1]]];
  await page.clock.setFixedTime(new Date(2015, 6, 4, 12));
  await page.reload();
  await page.locator("h2", { hasText: `${title} in other years` }).waitFor();
  const tiles = page.getByRole("list", { name: `${title} in other years` }).locator(".tile");
  const said = await tiles.evaluateAll((all) => all.map((one) => [one.querySelector(".name").textContent, one.querySelector(".more").textContent]));
  assert.deepEqual(said, [["2011", "4 years ago · 3 videos"], ["2010", "5 years ago · 1 video"], ["2003", "12 years ago · 2 videos"], ["1999", "16 years ago · 1 video"]]);
  await page.goto(`${home.address}#view=today`);
  await shows(page, title);
  assert.deepEqual((await drawn(page)).map((one) => [one.title, one.clips]), days.map(([year, many]) => [`${title} ${year}`, many]));
  await page.goto(home.address);
  await tiles.first().click();
  await shows(page, `${title} 2011`);
  // A day of which there is nothing else is not spoken of.
  await page.clock.setFixedTime(new Date(1900, 0, 1, 12));
  await page.goto(home.address);
  await page.reload();
  await page.locator("h2", { hasText: "Years" }).waitFor();
  assert.equal(await page.locator("h2", { hasText: "in other years" }).count(), 0);
  assert.deepEqual(page.complaints, []);
});
