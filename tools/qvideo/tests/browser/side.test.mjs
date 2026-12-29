// What stands on the left: each way in with how many there are; the letters on the right; and the strip of a still.
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { shows, vault } from "./open.mjs";

let [music, home] = [];
before(async () => ([music, home] = await Promise.all([vault(), vault({ purpose: "home" })])));
after(() => Promise.all([music?.close(), home?.close()]));
afterEach(() => Promise.all([music?.tidy(), home?.tidy()]));

/** What stands on the left, as `{ name: how many }`. */
const side = (page) => page.locator(".side .entry:visible").evaluateAll((all) => Object.fromEntries(all.map((one) => [one.querySelector(".text").textContent, one.querySelector(".many:not([hidden])")?.textContent])));
const said = (page) => page.locator(".top p.quiet").last().textContent();

test("every way in says how many there are, as its page does", async () => {
  for (const [made, names] of [[music, ["Artists", "Videos", "Decades", "Years", "Genres"]], [home, ["Years", "Videos"]]]) {
    const page = await made.open();
    const all = await side(page);
    assert.deepEqual(Object.keys(all).slice(0, names.length + 1), ["Home", ...names]);
    assert.equal(all.Videos, "600");
    for (const view of names) {
      await page.locator(".side").getByRole("link", { name: `${view} ${all[view]}`, exact: true }).click(); // (so a screen reader says it)
      await shows(page, view);
      assert.equal((await said(page)).split(" ")[0], all[view], view);
      assert.equal(await page.locator(".side [aria-current] .text").textContent(), view);
    }
    assert.deepEqual(page.complaints, []);
  }
});

/** How much two colours differ, as WCAG counts it: text needs 4.5. */
function contrast(...colours) {
  const [a, b] = colours.map((colour) => {
    const [r, g, b] = colour.map((c) => (c / 255 <= 0.04045 ? c / 255 / 12.92 : ((c / 255 + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  });
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

test("the numbers are orange and bold, with nothing behind them, by day and by night", async () => {
  for (const [colorScheme, orange] of [["light", [163, 76, 0]], ["dark", [250, 146, 55]]]) {
    const page = await music.open("#view=videos", { colorScheme });
    const panel = await page.locator(".side").evaluate((one) => getComputedStyle(one).backgroundColor.match(/\d+/g).map(Number));
    assert.ok(contrast(orange, panel) >= 4.5, `${colorScheme}: ${contrast(orange, panel)}`);
    const looks = await page.locator(".side .many:visible").evaluateAll((all) => all.map((one) => {
      const { color, backgroundColor, fontWeight } = getComputedStyle(one);
      return { chosen: Boolean(one.closest("[aria-current]")), color, name: getComputedStyle(one.previousElementSibling).color, backgroundColor, bold: fontWeight >= 700 };
    }));
    assert.ok(looks.length === 6 && looks.filter(({ chosen }) => chosen).length === 1);
    for (const one of looks) {
      assert.deepEqual([one.backgroundColor, one.bold], ["rgba(0, 0, 0, 0)", true]);
      assert.equal(one.color, one.chosen ? one.name : `rgb(${orange.join(", ")})`); // (orange cannot be read on the blue of what is chosen)
    }
  }
});

test("a genre and a decade lead to all of it", async () => {
  const page = await music.open("#view=genres");
  for (const view of ["Genres", "Decades"]) {
    await page.locator(".side").getByRole("link", { name: view }).click();
    await shows(page, view);
    const tile = page.locator(".tile").first();
    const [name, many] = await Promise.all([tile.locator(".name").textContent(), tile.locator(".more").textContent()]);
    await tile.click();
    await shows(page, name);
    assert.ok((await said(page)).startsWith(many), `${await said(page)}: ${many}`);
  }
  assert.deepEqual(page.complaints, []);
});

test("a letter jumps to where it begins", async () => {
  const page = await music.open("#view=videos");
  const letters = page.getByRole("navigation", { name: "Jump to a letter" });
  const wanted = (await letters.getByRole("button").allTextContents())[9];
  await letters.getByRole("button", { name: wanted }).click();
  const [first, before] = await page.evaluate(() => {
    const top = document.querySelector(".middle").getBoundingClientRect().top;
    const { store } = qvideo.page;
    const all = [...document.querySelectorAll(".clip")].filter((one) => one.getBoundingClientRect().top >= top - 2);
    const at = Math.min(...all.map((one) => Number(one.dataset.at)));
    const letter = (k) => qvideo.sort.letter(store.names.sort[store.centre[store.order[k]]]);
    const line = Array.from({ length: 6 }, (_, k) => letter(at + k));
    return [line, letter(at - 1)];
  });
  assert.ok(first.includes(wanted) && before !== wanted, `${wanted}: ${first} after ${before}`);
  await page.locator(".orders").getByRole("link", { name: "Longest" }).click();
  await page.waitForFunction(() => qvideo.page.state.sort === "-length");
  assert.equal(await letters.isVisible(), false);
  assert.deepEqual(page.complaints, []);
});

test("moving the pointer over a still shows ten moments of it", async () => {
  const page = await music.open("#view=videos");
  const still = page.locator(".clip .with").first();
  const { x, y, width } = await still.boundingBox();
  const at = () => page.locator(".strip").evaluate((one) => one.style.getPropertyValue("--at"));
  await page.mouse.move(x + width * 0.05, y + 20);
  assert.equal(await at(), "0");
  await page.mouse.move(x + width * 0.75, y + 20);
  assert.equal(await at(), "7");
  await page.waitForFunction(() => document.querySelector(".strip img").naturalWidth > 0);
  const [shown, frame] = await page.locator(".strip").evaluate((one) => [one.querySelector("img").getBoundingClientRect(), one.getBoundingClientRect()].map(({ left, width }) => [left, width]));
  assert.ok(Math.abs(shown[1] - 10 * frame[1]) < 1 && Math.abs(shown[0] + 7 * frame[1] - frame[0]) < 1, JSON.stringify([shown, frame]));
  assert.equal(await page.locator(".strip").count(), 1);
  await page.mouse.move(700, 5);
  assert.equal(await page.locator(".strip").count(), 0);
  assert.deepEqual(page.complaints, []);
});
