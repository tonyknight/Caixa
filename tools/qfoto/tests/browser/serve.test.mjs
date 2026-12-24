// The gallery served by `qfoto serve`: the same, and albums can be made and changed.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { library } from "./open.mjs";

let made;
let at;
before(async () => {
  made = await library({ family: true });
  at = await made.serve();
});
afterEach(() => made.tidy());
after(() => made?.close());

const WIDE = { viewport: { width: 1400, height: 850 } };
const picked = (page) => page.evaluate(() => {
  const { grid } = qfoto.gallery;
  return [...grid.picked].map((row) => grid.rows.indexOf(row)).sort((a, b) => a - b);
});
const drawn = (page) => page.evaluate(() => [...qfoto.gallery.grid.drawn].filter(([, photo]) => photo.classList.contains("picked")).map(([place]) => place).sort((a, b) => a - b));
const photo = async (page, place) => {
  const { x, y } = await page.evaluate((place) => {
    const { x, y } = qfoto.gallery.grid.drawn.get(place).getBoundingClientRect();
    return { x, y };
  }, place);
  return [x + 25, y + 40];
};

test("the same gallery, by its own scripts only", async () => {
  const page = await made.open("", { at, ...WIDE });
  const from = await made.open("", WIDE);
  const words = (page) => page.evaluate(() => [qfoto.gallery.grid.rows.length, document.title, ...[...document.querySelectorAll(".bar .button, .left .entry")].map((one) => one.innerText)]);
  assert.deepEqual(await words(page), await words(from));
  await page.waitForFunction(() => document.querySelectorAll(".photo.here").length > 5);
  // What is not one of its scripts does not run, wherever it comes from.
  const ran = await page.evaluate(async () => {
    const script = document.createElement("script");
    script.textContent = "window.ran = 1";
    document.head.append(script);
    const other = document.createElement("script");
    other.src = "2023/run.js";
    await new Promise((done) => ((other.onload = other.onerror = done), document.head.append(other)));
    return window.ran;
  });
  assert.equal(ran, undefined);
  assert.equal(page.complaints.length, 2, page.complaints.join("\n"));
  assert.ok(page.complaints.every((said) => /Content Security Policy/.test(said)));
  assert.deepEqual(from.complaints, []);
});

test("the map, the detail view and the full metadata work as from the folder", async () => {
  const page = await made.open("", { at, ...WIDE });
  await page.mouse.click(...(await photo(page, 0)));
  await page.getByText("Fingerprint", { exact: true }).or(page.getByRole("heading", { name: "Camera" })).first().waitFor();
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => qfoto.gallery.detail.pixels);
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Map", exact: true }).click();
  await page.waitForFunction(() => qfoto.gallery.map.chart.done && qfoto.gallery.map.buttons.size);
  assert.deepEqual(page.complaints, []);
});

test("a video can be moved through", async () => {
  const page = await made.open("#q=kind:video", { at });
  const parts = [];
  page.on("response", (answer) => /\.(mov|mp4|avi)$/i.test(answer.url()) && parts.push(answer.status()));
  await page.evaluate(() => qfoto.gallery.open(qfoto.gallery.grid.rows.find((row) => /mp4$/i.test(qfoto.gallery.store.name(row))) ?? qfoto.gallery.grid.rows[0]));
  await page.waitForFunction(() => qfoto.gallery.detail.playing?.readyState >= 2);
  const there = await page.evaluate(async () => {
    const { playing } = qfoto.gallery.detail;
    const to = playing.duration * 0.7;
    await new Promise((done) => ((playing.onseeked = done), (playing.currentTime = to)));
    return [playing.currentTime, to, playing.seekable.end(0) >= playing.duration - 0.01];
  });
  assert.ok(Math.abs(there[0] - there[1]) < 0.2 && there[2]);
  assert.ok(parts.length && parts.every((status) => status === 206), String(parts));
  assert.deepEqual(page.complaints, []);
});

test("several photos are selected with the pointer", async () => {
  const page = await made.open("", { at, ...WIDE });
  const click = async (place, ...keys) => {
    for (const key of keys) await page.keyboard.down(key);
    await page.mouse.click(...(await photo(page, place)));
    for (const key of keys) await page.keyboard.up(key);
  };
  const bar = page.locator(".several");
  await click(1);
  assert.deepEqual(await picked(page), []);
  assert.equal(await bar.isVisible(), false);
  await click(3, "Control"); // the one chosen before is the first
  assert.deepEqual(await picked(page), [1, 3]);
  assert.deepEqual(await drawn(page), [1, 3]);
  assert.equal(await bar.getByRole("status").innerText(), "2 photos selected");
  assert.match(await page.locator(".photo.picked").first().getAttribute("aria-label"), /, selected$/);
  await click(1, "Meta");
  assert.deepEqual(await picked(page), [3]);
  assert.equal(await bar.getByRole("status").innerText(), "1 photo selected");
  await click(3); // a plain click chooses one, and it alone
  assert.deepEqual(await picked(page), []);
  await click(6, "Shift");
  assert.deepEqual(await picked(page), [3, 4, 5, 6]);
  await click(2, "Shift");
  assert.deepEqual(await picked(page), [2, 3]);
  await bar.getByRole("button", { name: "Clear" }).click();
  assert.deepEqual([await picked(page), await drawn(page), await bar.isVisible()], [[], [], false]);
  assert.equal(await page.evaluate(() => qfoto.gallery.detail.shown), false);
  assert.deepEqual(page.complaints, []);
});

test("and with the keys", async () => {
  const page = await made.open("", { at, ...WIDE });
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("x");
  assert.deepEqual(await picked(page), [0]);
  await page.keyboard.press("Shift+ArrowRight");
  await page.keyboard.press("Shift+ArrowRight");
  assert.deepEqual(await picked(page), [0, 1, 2]);
  await page.keyboard.press("Shift+ArrowLeft");
  assert.deepEqual(await picked(page), [0, 1]);
  await page.keyboard.press("Escape");
  assert.deepEqual(await picked(page), []);
  await page.keyboard.press("Shift+End");
  const n = await page.evaluate(() => qfoto.gallery.grid.rows.length);
  assert.equal((await picked(page)).length, n - 1); // from the second to the last
  await page.keyboard.press("Home");
  assert.deepEqual(await picked(page), []);
  await page.keyboard.press("Control+a");
  assert.equal((await picked(page)).length, n);
  // Another query has other photos: none of them is selected.
  await page.getByRole("link", { name: /^2023/ }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === "date:2023");
  assert.deepEqual(await picked(page), []);
  // In the search box the keys are for its words.
  await page.keyboard.press("/");
  await page.keyboard.type("xa");
  await page.keyboard.press("Control+a");
  assert.deepEqual(await picked(page), []);
  assert.deepEqual(page.complaints, []);
});

/** What the left panel shows of a section, once it shows it. */
const section = (page, name) => page.getByRole("region", { name, exact: true });
const entries = (page, name) => section(page, name).evaluate((one) => [...one.querySelectorAll(".entry .name")].map((entry) => entry.textContent));
const eventually = async (what, wanted) => {
  let got;
  for (let k = 0; k < 60; k++) {
    got = await what();
    try {
      return assert.deepEqual(got, wanted);
    } catch {}
    await new Promise((done) => setTimeout(done, 50));
  }
  assert.deepEqual(got, wanted);
};
const window_ = (page) => page.getByRole("dialog");
const change = async (page, name, sort = "Albums") => {
  await section(page, sort).getByRole("button", { name: `Change ${name}`, exact: true }).click({ force: true });
  await window_(page).waitFor();
};
const gone = (page) => window_(page).waitFor({ state: "detached" });
const file = () => readFileSync(join(made.root, ".qfoto/albums.yaml"), "utf8");

test("what is searched for is saved as a smart album, changed and removed", async () => {
  const page = await made.open("", { at, ...WIDE });
  assert.equal(await page.getByRole("button", { name: "Save", exact: true }).count(), 0); // there is no query
  await page.getByText("Search for something, then save it here.").waitFor();
  await page.keyboard.press("/");
  await page.keyboard.type('person:"Ana Silva" date:2018 ', { delay: 5 });
  await page.getByRole("button", { name: "Save", exact: true }).click();
  const name = window_(page).getByLabel("Name");
  assert.equal(await name.inputValue(), "Ana Silva, 2018");
  await name.press("Enter");
  await gone(page);
  await page.getByText("Saved as “Ana Silva, 2018”").waitFor();
  await eventually(() => entries(page, "Smart albums"), ["Ana Silva, 2018"]);
  const link = section(page, "Smart albums").getByRole("link", { name: /^Ana Silva, 2018/ });
  assert.equal(await link.getAttribute("aria-current"), "true");
  await eventually(() => link.locator(".n").innerText(), String(await page.evaluate(() => qfoto.gallery.grid.rows.length)));
  assert.match(file(), /query: "?'?person:/);

  // Its query must be one that can be read, and it needs a name.
  await change(page, "Ana Silva, 2018", "Smart albums");
  const query = window_(page).getByLabel("Query");
  await query.fill("person:Ana date:never");
  await window_(page).getByRole("button", { name: "Save" }).click();
  assert.match(await window_(page).getByRole("alert").innerText(), /^never: A date is written/);
  await query.fill("");
  await query.press("Enter");
  await window_(page).getByText("A smart album needs a query").waitFor();
  await query.fill("person:Rosa");
  await window_(page).getByLabel("Name").fill("  ");
  await window_(page).getByRole("button", { name: "Save" }).click();
  await window_(page).getByText("It needs a name.").waitFor();
  await window_(page).getByLabel("Name").fill("Rosa");
  await window_(page).getByLabel("Description").fill("All of her");
  await window_(page).getByRole("button", { name: "Save" }).click();
  await gone(page);
  await eventually(() => entries(page, "Smart albums"), ["Rosa"]);
  assert.match(await section(page, "Smart albums").getByRole("link", { name: /^Rosa/ }).getAttribute("title"), /^All of her\nperson:Rosa/);

  // The same name again is refused, and said; Escape leaves all as it was.
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await window_(page).getByLabel("Name").fill("rosa");
  await window_(page).getByRole("button", { name: "Save" }).click();
  await window_(page).getByText("There is already a smart album called “Rosa” here.").waitFor();
  assert.ok(page.complaints.every((said) => /409/.test(said)));
  page.complaints.length = 0;
  await page.keyboard.press("Escape");
  await gone(page);

  await change(page, "Rosa", "Smart albums");
  await window_(page).getByRole("button", { name: "Use what is shown now" }).click();
  assert.equal(await window_(page).getByLabel("Query").inputValue(), 'person:"Ana Silva" date:2018');
  await window_(page).getByRole("button", { name: "Remove…" }).click();
  await window_(page).getByText("The photos it finds stay.").waitFor();
  await window_(page).getByRole("button", { name: "Remove" }).click();
  await gone(page);
  await page.getByText("Search for something, then save it here.").waitFor();
  assert.doesNotMatch(file(), /Rosa/);
  assert.deepEqual(page.complaints, []);
});

test("photos are put in an album and taken out of it", async () => {
  const page = await made.open("", { at, ...WIDE });
  const bar = page.locator(".several");
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("x");
  await page.keyboard.press("Shift+ArrowRight");
  await page.keyboard.press("Shift+ArrowRight");
  await bar.getByRole("button", { name: "Add to an album…" }).click();
  await window_(page).getByRole("textbox").fill("The best");
  await page.keyboard.press("Enter");
  await gone(page);
  assert.deepEqual(await picked(page), []);
  await page.getByText("3 photos in the new album “The best”").waitFor();
  await page.getByRole("link", { name: "Show it" }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === 'album:"The best"');
  assert.equal(await page.evaluate(() => qfoto.gallery.grid.rows.length), 3);

  // One more, from the panel on the right; those already there are not counted twice.
  await page.getByRole("link", { name: /^All photos/ }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === "" && qfoto.gallery.grid.rows.length > 40);
  await page.mouse.click(...(await photo(page, 4)));
  const right = page.locator(".right");
  await right.getByRole("button", { name: "Add to an album…" }).click();
  await window_(page).getByRole("button", { name: /^The best/ }).click();
  await gone(page);
  await page.getByText("1 photo added to “The best”").waitFor();
  await right.getByRole("link", { name: "The best" }).waitFor();
  await page.keyboard.press("Control+a");
  await bar.getByRole("button", { name: "Add to an album…" }).click();
  await window_(page).getByRole("textbox").fill("best");
  await page.keyboard.press("Enter");
  const n = await page.evaluate(() => qfoto.gallery.grid.rows.length);
  await page.getByText(`${n - 4} photos added to “The best”, 4 already in it`).waitFor();

  // Taken out while the album is looked at: the others stay where they are.
  await section(page, "Albums").getByRole("link", { name: /^The best/ }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === 'album:"The best"');
  await page.mouse.click(...(await photo(page, 0)));
  await page.keyboard.press("Shift+End");
  await page.keyboard.press("x");
  const left = await page.evaluate(() => [...qfoto.gallery.grid.rows].filter((row) => !qfoto.gallery.grid.picked.has(row)));
  assert.equal(left.length, 1);
  await bar.getByRole("button", { name: "Take out of “The best”" }).click();
  await page.getByText(`${n - 1} photos taken out of “The best”`).waitFor();
  assert.deepEqual(await page.evaluate(() => [...qfoto.gallery.grid.rows]), left);
  assert.equal(await bar.isVisible(), false);
  assert.deepEqual(page.complaints, []);
});

test("albums and folders are made, named, moved and removed, and what is shown follows", async () => {
  const page = await made.open("#q=date:2018", { at, ...WIDE });
  const anew = async (name, folder = false) => {
    await page.getByRole("button", { name: "New album or folder" }).click();
    if (folder) await window_(page).getByLabel(/^A folder/).check();
    await window_(page).getByLabel("Name").fill(name);
    await page.keyboard.press("Enter");
    await gone(page);
  };
  await page.waitForFunction(() => qfoto.gallery.grid.rows.length === 9);
  await page.keyboard.press("Control+a");
  await page.getByRole("button", { name: "New album or folder" }).click();
  assert.equal(await window_(page).getByLabel("With the 9 photos selected").isChecked(), true);
  await window_(page).getByLabel("Name").fill("Summer");
  await page.keyboard.press("Enter");
  await gone(page);
  await anew("Winter");
  await anew("Trips", true);
  await eventually(() => entries(page, "Albums"), ["The best", "Summer", "Winter", "Trips"]);

  // Looked at, it is given another name and place: it is still what is looked at.
  await section(page, "Albums").getByRole("link", { name: /^Summer/ }).click();
  await page.waitForFunction(() => qfoto.gallery.state.q === "album:Summer");
  await change(page, "Summer");
  await window_(page).getByLabel("Name").fill("Summer 2018");
  await window_(page).getByLabel("In the folder").selectOption({ label: "Trips" });
  await window_(page).getByRole("button", { name: "Save" }).click();
  await gone(page);
  await page.waitForFunction(() => qfoto.gallery.state.q === 'album:"Summer 2018"');
  assert.equal(await page.evaluate(() => qfoto.gallery.grid.rows.length), 9);
  await eventually(() => decodeURIComponent(page.url()).split("#")[1], 'q=album:"Summer+2018"');
  await eventually(() => entries(page, "Albums"), ["The best", "Winter", "Trips"]);
  await section(page, "Albums").getByRole("button", { name: "Trips", exact: true }).click();
  await eventually(() => entries(page, "Albums"), ["The best", "Winter", "Trips", "Summer 2018"]);

  // Its place among the others.
  await change(page, "Winter");
  const place = window_(page).getByLabel("Its place");
  assert.deepEqual(await place.locator("option").allInnerTexts(), ["First", "After The best", "After Trips"]);
  assert.equal(await place.evaluate((one) => one.selectedOptions[0].text), "After The best");
  await place.selectOption({ label: "First" });
  await window_(page).getByRole("button", { name: "Save" }).click();
  await gone(page);
  await eventually(() => entries(page, "Albums"), ["Winter", "The best", "Trips", "Summer 2018"]);
  // A folder cannot be put in itself: it is not offered.
  await change(page, "Trips");
  assert.equal(await window_(page).getByLabel("In the folder").count(), 0);
  await window_(page).getByRole("button", { name: "Remove…" }).click();
  await window_(page).getByRole("button", { name: "Remove" }).click();
  await gone(page);
  await eventually(() => entries(page, "Albums"), ["Winter", "The best", "Summer 2018"]);
  await page.waitForFunction(() => qfoto.gallery.state.q === 'album:"Summer 2018"');
  // Removed while it is looked at: all photos are shown.
  await change(page, "Summer 2018");
  await window_(page).getByRole("button", { name: "Remove…" }).click();
  await window_(page).getByText("The 9 photos in it stay in the library.").waitFor();
  await window_(page).getByRole("button", { name: "Remove" }).click();
  await gone(page);
  await page.waitForFunction(() => qfoto.gallery.state.q === "" && qfoto.gallery.grid.rows.length > 40);
  // What was made is there when the page is opened again, also from the folder.
  const from = await made.open("", WIDE);
  await eventually(() => entries(from, "Albums"), ["Winter", "The best"]);
  assert.deepEqual([...page.complaints, ...from.complaints], []);
});

test("by keyboard alone", async () => {
  const page = await made.open("#q=date:2019", { at, ...WIDE });
  await page.keyboard.press("/");
  await page.keyboard.press("Tab");
  assert.equal(await page.evaluate(() => document.activeElement.textContent), "Save");
  await page.keyboard.press("Enter");
  await window_(page).waitFor();
  await page.keyboard.type("Nineteen");
  await page.keyboard.press("Enter");
  await gone(page);
  await eventually(() => entries(page, "Smart albums"), ["Nineteen"]);
  const button = section(page, "Smart albums").getByRole("button", { name: "Change Nineteen" });
  await section(page, "Smart albums").getByRole("link", { name: /^Nineteen/ }).focus();
  await page.keyboard.press("Tab");
  assert.equal(await button.evaluate((one) => one === document.activeElement && getComputedStyle(one).opacity), "1");
  await page.keyboard.press("Enter");
  await page.keyboard.press("ArrowRight"); // a key for the window, not for the photos behind it
  assert.equal(await page.evaluate(() => qfoto.gallery.grid.chosen), -1);
  await page.keyboard.press("Escape");
  await gone(page);
  assert.equal(await button.evaluate((one) => one === document.activeElement), true);
  assert.deepEqual(page.complaints, []);
});

test("when the server is gone it says so, and nothing is lost", async () => {
  const page = await made.open("#q=date:2019", { at, ...WIDE });
  await page.route("**/.qfoto/changes", (route) => route.abort());
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await window_(page).getByLabel("Name").fill("Later");
  await page.keyboard.press("Enter");
  await window_(page).getByText("qfoto does not answer. Is “qfoto serve” still running?").waitFor();
  await page.unroute("**/.qfoto/changes");
  await page.keyboard.press("Enter");
  await gone(page);
  await page.getByText("Saved as “Later”").waitFor();
});

test("from the folder, and read-only, nothing of it is offered", async () => {
  const quiet = await made.serve("--read-only");
  for (const where of [undefined, quiet]) {
    const page = await made.open("", { at: where, ...WIDE });
    await page.mouse.click(...(await photo(page, 1)));
    await page.keyboard.press("x");
    await page.keyboard.press("Shift+ArrowRight");
    assert.deepEqual(await picked(page), []);
    assert.equal(await page.locator(".several").isVisible(), false);
    // The albums made before are there and work.
    await section(page, "Albums").getByRole("link", { name: /^The best/ }).click();
    await page.waitForFunction(() => qfoto.gallery.state.q === 'album:"The best"');
    assert.equal(await page.evaluate(() => qfoto.gallery.grid.rows.length), 1);
    for (const name of [/^Save$/, /^Change /, /album…$/, /^New album/]) assert.equal(await page.getByRole("button", { name }).count(), 0);
    assert.deepEqual(page.complaints, []);
  }
});
