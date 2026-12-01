---
hierarchy:
- Istanbul
- InterfaceUpdates
last_reviewed: 2026-12-01
status: complete
origin_branch: working
execute_branch: 2026-Istanbul/InterfaceUpdates
---

# InterfaceUpdates Completion

This is the project's one completion report. The board has 23 tickets:

- 21 from the Requirements, built from 2026-11-30 to 2026-12-01;
- two hot fixes (`20261130-22` and `-23`), after the maintainer found the PDF import's enriching
  stage running on one worker of twelve.

The maintainer imported about 2,100 PDFs with the hot fixes in, then asked for the rest of the
board. Every test file the project touched passes in the development container (see
*Verification*). The project closes when the branch is merged into `working`.

## Summary

The box's pages were Chattr's: one `index.html` that listed every person, group and mail (17 MB
on the maintainer's box), with the PDFs on pages of their own, apart. Now Caixa draws the box's
pages itself, as a **shell**:

- **One base page and one sidebar everywhere:** Caixa (All, Unrecognized, Names to match,
  Unassigned), Identities (four categories and their subcategories) and Collections (Group Texts,
  Mail by account, Documents ▸ PDF; Photos, Video, Audio and Notes not yet). The sidebar also
  holds a find box.
- **A dashboard** for `index.html`: totals, years by source, one fixed-size card per collection,
  identities by category and kind, Needs you, recent imports. It names no one, so its size no
  longer grows with the box.
- **Identities:** people, businesses and organizations (a new `kind`). Each has a page, with the
  years and sources combined as filters, a week-by-week calendar, groups and identities in
  common, and every entry from them or about them, across messages, mail, voicemail and
  documents.
- **Documents joined to identities:** a document's author is an identity, a person a file name
  tags (`[Ana Costa]`) is linked as named, and other names wait in **Names to match** with their
  best match.
- **Every list is data in pieces** (`.data/`, at most 2 MB each), loaded by script tag from disk
  and by fetch when served. The same pages work from the folder, served by Caixa with tools,
  read-only, and with scripts off.
- **A section contract**, so a new source (photos next) joins the sidebar, the dashboard and the
  identity pages by registering one section.
- **Existing boxes move to the shell** on their first opening. Chattr, in a box, now writes data
  and conversation pages only.
- **Long jobs use the Workers setting** (D15): enrichment, embedding, OCR reprocessing,
  summaries, translation and the dry run.

## Scope

As the Requirements (approved 2026-11-30) set it: R1 to R15 and decisions D1 to D15. Out of scope,
as agreed:

- handles in Names to match (D9);
- tests at the full target scale (D14);
- search across mail and messages, and Ask beyond documents (Stage 2);
- photos, video, audio and notes themselves, which are present only as planned sections.

## What was built

| Ticket | What |
| --- | --- |
| 01 | The PDFs on today's index, kept current after every import (this was the bridge until the shell replaced the index). |
| 02 | Migration 8: `people.kind`, the roles `author` and `named`, `found_names` and `found_name_items`. |
| 03 | Authors as identities: organized authors at once, model-found authors waiting; match, rename and merge refile. |
| 04 | Tags in file names linked to the identities they name; the others wait as found names. |
| 05 | Found names in the service and the CLI: `identities.names/match/new/tag/undo`, `caixa identities …`. |
| 06 | The section contract and the shell's drawing (changed files only, recorded in `.caixa/shell-pages.json`). |
| 07 | Data pieces and the loader (script tags from disk, fetch served) and the virtual list. |
| 08 | Chattr in a box: lists and per-year entries as data, no index, person or group pages. |
| 09 | The base page and the sidebar, the same counts on every page. |
| 10 | The dashboard. |
| 11 | The identities page: views, filter, kinds, sort, letter rail. |
| 12 | Authoring on the identities page: selection, drag onto categories, merge by drop, kinds, subcategories, the work bar. |
| 13 | Group Texts and Mail (each account's conversations, by label). |
| 14 | Documents and PDF in the shell; documents as identity-page entries. |
| 15 | The identity page: filters, calendar, entries by year, scripts-off fallback. |
| 16 | The identity page's tools (rename, merge, kind, category, names and handles). |
| 17 | Names to match: the page (tabs by source, best match, Match, Another…, New identity, Just a tag, Undo). |
| 18 | Find: an index by first letter from disk, and search inside documents served. |
| 19 | Existing boxes move to the shell; Chattr's data mode on; the shell drawn after every draw. |
| 20 | Two modes end to end: the pause while Caixa works, read-only, box selection, the calendar's weeks, groups in common, and the Playwright suite. |
| 21 | Documentation: README, the box README, Collector.md (the box's pages, the section contract), this report, Development.md. |
| 22 | Hot fix: documents read and embedded by several workers at once. |
| 23 | Hot fix: every long job uses the Workers setting. |

## Deviations from the plan

- **Reset filters** on an identity page shows everything; the page's first opening chooses the
  latest year instead (an identity with 48,000 entries would otherwise load them all).
- **Names to match** lives at `People/Names to match.html`, beneath Unrecognized in the sidebar,
  named as R10 names it.
- **Collectors draw the shell themselves:** a collector's `run` leaves the box fully drawn (Chattr
  imports and refreshes, the PDF import), so the command line and the tests get the same box as
  the window. The service draws it after document enrich and reprocess.
- **The old index's end-to-end tests** were replaced, not ported line by line: they were written
  against Chattr's index markup. `web/tests/e2e-box.test.ts` covers the same behaviour on the
  shell.
- **Recently added** lists only the imports that added something, and the messages sources show
  as Messages.

## Issues along the way

- **Single-threaded enrichment** (hot fixes 22 and 23): 12 workers set, 5 % CPU. Now every long
  job shares out its waiting and keeps saving on one thread (`caixa.parallel.in_parallel`, D15).
- **Parallel reading made names depend on timing:** of two near-identical documents, which took
  the plain name and which " (2)" varied. `in_parallel(ordered=True)` saves in item order, still
  with at most `workers` waiting, so stops hold.
- **Two drawings at once** (a redraw on opening, and a correction) could both add the same found
  name and fail on the unique key; the insert is now race-safe.
- **Chattr's people who are no identity yet** (a handle, an address with a name) had no page once
  Chattr stopped drawing person pages; the shell draws theirs.
- **The removed list** (people the owner removed) is honoured by the shell everywhere.
- **Hidden attributes overridden by CSS:** served-only buttons showed from disk until `[hidden]`
  won.
- **Mail's counts** came from the master's thread table, which a direct mail import does not
  fill; they come from Chattr's lists now, as the Mail pages do.
- **Script tests share one `Caixa` object** across pages; a page's start-up check now does nothing
  once a newer page's script has taken over.

## Known limitations

- **The sidebar's counts are in every page**, so a change in a count rewrites every shell page,
  identity pages included (written only when changed, but at 5,000 identities, 5,000 writes for
  one count).
- **Safari** has not been tried (the maintainer's step in the testing guide).
- **Full-scale tests** (400,000 items, 5,000 identities) are not part of this project (D14); the
  size rules were checked on the synthetic family's box.
- **Handles in Names to match** wait for a later project (D9): they stay in Unrecognized.
- **Dropping a handle from Unrecognized onto a category** is covered by the script tests, not end
  to end.

## Verification

In the development container (Linux, Chromium):

- **Python:** every test file the project touched, and every file that read Chattr's pages,
  documents, PDFs, identities or mail, run in parallel groups: all pass (75 files at ticket 19,
  more since). mypy: 8 errors, the baseline.
- **Script tests:** `pnpm --dir web exec vitest run shell-script`: 33 pass.
- **End to end:** every Playwright file (`web/tests/e2e-*.test.ts`) passes, `e2e-box` twice in a
  row.
- **The full suite** (`python -m pytest`, `pnpm --dir web test`, mypy) runs at the end, with the
  maintainer's go-ahead, before the merge.

## Testing guide

Run the suites above and confirm they pass. Then try the project on the Mac, on a copy of a real
box first.

**Set up (once):**

```bash
./tools/install.sh --languages "eng por"
source .venv/bin/activate
caixa doctor
```

**Try in order:**

1. **The move:** open an existing box with `caixa serve`. The first opening redraws it as the
   shell (a refresh job). `index.html` should be the dashboard, and a page you put in the box
   yourself should still be there.
2. **The dashboard:** totals, years by source, the cards all one size, Identities by category and
   kind, Needs you, Recently added. Check `index.html`'s size: under 300 KB whatever the box holds.
3. **The sidebar:** the same counts on every page. Mail's accounts, the subcategories, Documents ▸
   PDF.
4. **Identities:** `People/People.html`. Try each view, the filter (a phone number, an alias), the
   kinds, the sort, the letter rail. Scroll the whole list: it should stay smooth.
5. **Sorting (served):** ⌘-click, Shift-click, a box drawn over empty space. Drag onto a category
   and onto Unassigned. Drop one tile onto another to merge them. Add, rename and remove a
   subcategory. **Update the pages**: while Caixa works, the bar says so and changes wait.
6. **An identity's page:** pick someone with years of messages and a document. Combine years and
   sources, use **Reset filters**, click a week in the calendar, follow "In common". Check that
   the address keeps the choice.
7. **Documents and identities:** a document's author should be an identity with the document on
   their page; a person tagged in a file name (`[Ana Costa]`) should have it too, as named.
8. **Names to match:** match an author, make a new identity of another, keep a tag, undo one.
   `caixa identities names` should agree.
9. **Find:** from disk, type the first letters of a name, an alias, a title, a tag. Served, words
   from inside a document should appear under **Inside documents**.
10. **Both modes:** open the box from Finder (`index.html`, `file://`) in **Safari** and in
    Chrome: every page, the lists, the identity page's filters and calendar, find. Then with
    `caixa serve --read-only`: the pages and no tool. Optionally with scripts off (Safari,
    Develop menu): every link works and each list shows its first page.
11. **Workers:** import a few hundred PDFs with enrichment on and watch the CPU: the Workers
    setting should be in use. Summaries and translations with a local endpoint too.
12. **Undo and Start again:** undo the last import; the shell should be redrawn as the box was.
    **Start again** should remove the shell's pages and `.data/` with the rest.

**Report back:** how long the first redraw took on the real box, `index.html`'s size, and anything
Safari did differently.

### Each ticket's acceptance criteria, to check by hand

#### 20261130-01: The PDFs on today's index

Superseded by the dashboard (ticket 19): after a PDF import, the sidebar's **Documents ▸ PDF**
shows the count at once, and an import that adds nothing leaves `index.html` as it was.

#### 20261130-02: Migration 8

Open a box made before the project: it opens, its people have the kind person, documents' authors
are linked as `author`. `sqlite3 .caixa/caixa.sqlite '.schema found_names'` shows the table.

#### 20261130-03: Authors as identities

Import organized PDFs: each author is an identity (a business, or the person of that name). With
the model reading, its authors wait in Names to match. Match one: its documents are filed under the
identity's name, and undo puts them back. Rename the identity: its documents follow.

#### 20261130-04: Tags in file names

A file name tag naming an identity links the document to them as named (on their page). Another tag
waits in Names to match, under Tags in file names, and does not count in Needs you.

#### 20261130-05: Found names, service and CLI

`caixa identities names`, then `match`, `new --kind business`, `tag`, `undo`: each takes effect at
once, and the next import applies the decision by itself.

#### 20261130-06: The section contract and the drawing

Draw twice in a row: nothing is written the second time. `.caixa/shell-pages.json` lists the
shell's files. A served page runs `shell.js` under the box's policy (no error in the console).

#### 20261130-07: Data files and the loader

Find `.data/` folders beside `People/People.html`, `Documents/PDF/PDF.html` and each identity's
page: no piece over 2 MB. Delete one piece: the page names it and the rest works. Browse in the
window does not list `.data/`.

#### 20261130-08: Chattr in a box

`chattr-cli` on its own, outside a box, still draws its index and person pages. In a box,
`.caixa/work/chattr/lists.json` and each identity's `.data/entries-<year>-<n>.js` are written, and
conversation pages are unchanged.

#### 20261130-09: The base page and the sidebar

Every page has the sidebar with the same counts. Served, drop identities on a category.

#### 20261130-10: The dashboard

As step 2. Needs you's buttons show only when served.

#### 20261130-11: The identities page

As step 4. Each tile opens the identity's page.

#### 20261130-12: Authoring on the identities pages

As step 5. Also Kind, Rename, Delete and Name… on a selection.

#### 20261130-13: Group Texts and Mail

`Groups/Group Texts.html` lists the groups. `Mail/<account>/<account>.html` lists conversations
newest first, and a label filters them. `index.html` holds no mail list.

#### 20261130-14: Documents and PDF in the shell

The PDF pages have the sidebar; the documents list loads from its pieces; documents appear on their
authors' and named identities' pages; the Documents card is on the dashboard.

#### 20261130-15: The identity page

As step 6. With scripts off, the latest year's entries are in the page.

#### 20261130-16: Identity page authoring

Served, rename, merge into another, set the kind and the category, add a handle; the changes wait
for Update the pages. From disk, no tool shows.

#### 20261130-17: Names to match

As step 8. The page is reached from Needs you and from Caixa ▸ Unrecognized.

#### 20261130-18: Find and search

As step 9.

#### 20261130-19: Existing boxes move to the shell

As step 1. Undo and Start again know the shell's files (step 12).

#### 20261130-20: Two modes, end to end

As step 10. Also: while Caixa works, the work bar says what it is doing and changes wait.

#### 20261130-21: Documentation

README (The box's pages), the box README a new box gets, Collector.md (The box's pages; Adding a
source: the section contract), this report and Development.md describe what was built.

#### 20261130-22: Documents read and embedded by several workers

As step 11, with enrichment and an embedding model.

#### 20261130-23: Every long job uses the Workers setting

Summaries and translations with a local endpoint, `caixa documents reprocess`, and the dry run use
the Workers setting.

## Next

- Photos, as the first new source through the section contract, with tags on photos as found
  names.
- Handles in Names to match (D9).
- The size checks at the target scale (R15, D14), and sidebar counts that do not rewrite every page
  when one changes.
