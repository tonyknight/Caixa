---
project: Istanbul/InterfaceUpdates
written: 2026-12-02
---

# InterfaceUpdates Completion

Written after the maintainer approved every gate (2026-12-02), as the project's rules require. It
says what was built, where it differs from the plan, what went wrong along the way, what is not
done, what was verified, and how to try it by hand, Safari included.

## Summary

The box's pages now say what the box holds and stay small however much it holds, from disk, with
Caixa running and read-only. They were built **onto Chattr's own index and identity pages**
(D16), one ticket at a time, each stopping at a screenshot gate that the maintainer approved:

- the sidebar regrouped (Caixa, Identities, Collections), shared with the document pages;
- a **dashboard** of fixed-size cards, with documents (PDF) as a source like the others;
- **kinds** (people and businesses), a **filter**, **sort** and **letter rail**;
- the index's long lists **as data** (`.data/`), so `index.html` is about 190 KB at 5,000 identities
  and 20,000 mail conversations;
- the **identity page** with a left bar, chips, one calendar and search inside the texts;
- the **PDF page** with one heat map and its filters;
- **Names to match**, the **find box**, **read-only**, and **full-text search of messages**.

The first attempt (tickets 06–21 of 2026-11-30) was withdrawn on 2026-12-01; why, and what changed,
is in [`Development.md`](../../../../Development.md#interfaceupdates-the-boxs-pages-at-scale-2026-11-30-to-2026-12-02)
and the briefing.

## Scope

Built, with its gate where it changes a screen:

| Ticket | What | Gate |
| --- | --- | --- |
| 01 | The sidebar regrouped | approved |
| 02 | The dashboard | approved |
| 03 | Kinds on the index | approved |
| 04 | The filter, sort and letter rail | approved |
| 05 | The index's long lists as data | approved |
| 06 | The identity page | approved |
| 07 | The PDF page | approved |
| 08 | Names to match, the view | approved |
| 09 | Find | approved |
| 10 | Read-only and both modes, end to end | approved |
| 11 | Documentation and this guide | read by the maintainer |
| 12 | Full-text search of messages | no screen |

(Tickets 01–05, the first attempt's, and the hot fixes 22–23 of 2026-11-30, are in
[`Development.md`](../../../../Development.md).)

## Deviations from the plan

- **Calendar by month, not by week** (ticket 06): the maintainer asked, at the gate, for a calendar by month with
  the months named once beneath the boxes.
- **The kind chips** are only on All and Unassigned and have no "All kinds" (tickets 03, 04): in a
  category they contradicted the sorting.
- **The dashboard opens first**, and its card for each source shows its months and count only (the
  "Most:" line overflowed and was dropped).
- **Names to match** only knows document authors and file-name tags today; handles are not yet
  recorded as found names, so the Handles tab appears when a source records them.
- **The find index is written only when a program using Chattr asks** (`overview["find"]`): Chattr
  alone writes none and draws no find box, so its own tests are unchanged.
- **A new identity from Names to match** takes the name typed (`identities.new` takes `name`); it is a
  business when the name ends in a company suffix, else a person.
- **`caixa doctor` has no line for the size of the search index or the `.data/` folder** (offered on
  ticket 12; not asked for).

## Issues along the way

The table is in [`Development.md`](../../../../Development.md#interfaceupdates). In short: plans
written after code (twice); screenshots in the repository (history rewritten, D22); five tests of the
old person page replaced with the maintainer's agreement; two stale pinned lists in tests; a class name shared by
the tiles and a new table; long mail rows 3 px tighter than before (found by comparing at the
gate); and `caixa serve` printing no link when pages were being drawn again at start.

## Known limitations

- **Safari from disk is not tried.** Loading `.data/` pieces by script tag from `file://` works in
  Chromium; the maintainer tries it in Safari (steps below).
- **The full test suite was not run** for this project; the suites its tickets touch were (see
  Verification).
- **Tests changed**, for the maintainer to confirm (D18): five agreed on 2026-12-02 (three in
  `tools/chattr/tests/test_render_pages.py`, one in `tests/test_mail_pages.py`, one in
  `web/tests/e2e-browse.test.ts`); and two made in ticket 09 and noted there:
  `tests/test_chattr_collectors.py::test_nothing_in_the_box_is_named_by_a_hash` now allows the
  hidden `.data` folder at the box's top, and `tests/test_web_server.py::test_page_script_hashes_…`
  now reads the list from `web.PAGE_SCRIPTS` (it had lacked `person.js` since ticket 06).
- `tests/e2e-categories.test.ts` "merges by dropping one person onto another" cannot run with
  the page forced onto tiny windows (`CHATTR_WINDOW=4`): it drops onto a tile that is not in the
  current view, which is not on the page then, as it should not be.
- **Names to match** shows 100 names at a time with **Show more**.
- A very broad prefix in a message search (`palav*`) can take about 2 s on 400,000 items.
- The Handles of an identity found by names alone are not matched by who shares their items (only a
  document's author is).

## Verification

Run on 2026-12-02, in the container, on the synthetic family only:

| Suite | Result |
| --- | --- |
| Chattr (`cd tools/chattr && python -m pytest -q tests`) | 940 passed |
| Caixa, the files the tickets touch (`PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_dashboard.py tests/test_textsearch.py tests/test_identities_names.py tests/test_documents_view.py tests/test_mail_pages.py tests/test_worker_protocol.py tests/test_service_people.py tests/test_chattr_collectors.py tests/test_reset.py tests/test_web_server.py tests/test_serve.py tests/test_service_box.py tests/test_repository_hygiene.py`) | 226 passed |
| Browser (`cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-sort-mail.test.ts tests/e2e-clean-mail.test.ts tests/e2e-big.test.ts tests/e2e-names.test.ts tests/e2e-find.test.ts tests/e2e-readonly.test.ts tests/e2e-pages.test.ts tests/e2e-approved.test.ts`) | 51 passed |
| The old browser suites with the page forced onto data pieces and windows (`CHATTR_INLINE_LIMIT=3 CHATTR_FIRST_SCREEN=2 CHATTR_WINDOW=4`) | all pass but the one named above |

Also measured: `index.html` is 191 KB with 4,875 identities, 450 groups and 20,000 mail
conversations (the limit was 300 KB), every piece is at most 2 MB, and message search takes about
8 ms for a word on 400,000 items. `mypy` does not run in the container and was not run.

## Testing guide

You need a Mac with a box that has messages, mail and PDFs, `caixa serve`, Chrome and Safari.
Look at each page in light and dark (System Settings ▸ Appearance). Every step says what to see.

### Before you start

```bash
git pull origin 2026-Istanbul/InterfaceUpdates     # if it says the branches diverged, the history was rewritten once: reset to origin
caixa serve --box ~/Our\ Box                          # Caixa running: the index at Browse ▸ Open the box's index page
```

In Caixa, **Update the pages** once, so every page is drawn by this version. Then open
`~/Our Box/index.html` straight from Finder in Chrome, then in **Safari**.

### Safari, from the folder (do this first)

1. Open `index.html` in Safari. It opens on the **Dashboard**. Click **All**: the identities appear
   in a moment and the footer says how many. If a long list shows only its first screen and a red
   note names a file (`identities-2.js`…), Safari did not load a piece: note which, and whether
   Safari's Develop ▸ Show JavaScript Console says anything.
2. Scroll All to the middle, press a letter on the right: the page goes there.
3. Open **Mail**: scroll; the rows keep their size and the account heading is above its card.
4. Type a name in the find box at the top of the sidebar: results are grouped; Escape clears it.
5. Open an identity's page, a PDF's page, and Documents ▸ PDF: no blank page, the sidebar is there.

### 01 The sidebar

- The sidebar reads Dashboard; Caixa (All, Unrecognized, Names to match when Caixa serves the page,
  Unassigned); Identities; Collections (Group Texts, Mail, and under Documents, PDF). There is no
  "Conversations", and nothing for a source the box does not hold.
- Chevrons fold and unfold; the folds are remembered; counts are small and orange (white on the
  chosen row in light, dark on it in dark).
- The same sidebar is on the PDF page and an author's page, with PDF marked.

### 02 The dashboard

- Four totals, one chart across the years (years with ten items or fewer are left out and the card
  says how many), one card per source the box holds, identities by category, **Needs you**,
  **Recently added** (the last five imports that added something).
- Opened from the folder, the buttons in Needs you do not show; with Caixa running they do.
- Documents appear as a source: a card, a colour in the chart, a row in All's table.

### 03 Kinds

- A business's tile is squarer than a person's. On All and Unassigned, **People** and **Businesses**
  chips narrow the view; press one again to let everyone back. In Family there are no chips.
- In Caixa, select someone and use **Is a: Person / Business** in the footer; **Update the pages** draws it.

### 04 Filter, sort, letter rail

- Type part of a name, a handle or an alias in the filter: the view narrows as you type.
- **Sort** by Name, Most items and Latest; the letter rail jumps to a letter. The tile's name is larger than the line below it; hovering shows the breakdown by source.

### 05 The index as data

- `~/Our Box/.data/` exists (hidden: ⌘⇧. in Finder) and holds `identities-…`, `mail-…`, `find-…` files of at most 2 MB.
- With a large box, All and Mail scroll smoothly; selecting (Unassigned, in Caixa) a range with
  Shift-click across the whole list selects all of it, and dragging moves all of it.
- Rename `.data/identities-2.js` temporarily: the page names it in red and the rest works. Rename it back.
- Turn scripts off (Safari ▸ Settings ▸ Advanced ▸ Show Develop menu ▸ Disable JavaScript): the index shows its first screen
  and says how many more there are; links work.

### 06 The identity page

- A left bar with the name, kind and category; **Years** and **Sources** as toggles with the year (or source) above its count; **How … is linked**; **Reset filters**.
- Toggle two years and a source: the entries narrow; chips beside the count remove each choice; the address keeps them (reload).
- One calendar of months for the years chosen, the months named once beneath the boxes, a month goes to its entries; the ramp is yellow to orange.
- In Caixa: **Rename**, **Merge into…**, **Names and handles**, **Is a person / business** beside the name; none of them from the folder. With a filter set, the search field reads inside the texts.
- The documents by or naming them are entries under PDF.

### 07 The PDF page

- Documents ▸ PDF: one heat map by month, the even years named under it; authors as tiles; **All**, **Matched**, **Unrecognized**, **Unassigned**; counts in orange.
- Years: five at a time with chevrons that open the earlier or later years; choose two and the heat map follows; **All years** clears them.
- **Tags** opens the known tags with an **Or / And** switch.
- From the folder a field filters titles, authors and tags; in Caixa it searches inside the documents and **Ask** answers.

### 08 Names to match (Caixa only)

- Under Unrecognized. Tabs by source; a table with **Match** where there is a best match and one field.
  The hint "Or type a few letters of a name…" is on the first row only.
- Type letters: identities containing them are listed, and "Create “…” as a new identity". Match
  one: the row shows the decision and **Undo**, the count falls in the sidebar, the tabs and Needs you together.
- From the folder neither the entry nor the view shows.

### 09 Find

- At the top of the sidebar on the index and the PDF pages. From the folder: names, other names, document titles and tags.
- With Caixa it is labelled **Search everything** and also finds words inside messages, mail and documents, each result saying what it is; a document result opens at its page.
- With scripts off the box does not show.

### 10 Read-only and both modes

```bash
caixa serve --read-only --box ~/Our\ Box
```

- No tool on any page: no ×, no name fields, no drag, no Rename or Merge, no Names to match, no Correct buttons, and no hint on how to sort. Reading, filtering, finding and searching still work.
- Try a change from Caixa's own window (People ▸ rename): it is refused with a message.

### 11 This documentation

- Read [`README.md`](../../../../README.md) (the table and "The box's pages"),
  [`docs/Documentation/Collector.md`](../../../../docs/Documentation/Collector.md#the-boxs-index-page) (the index, find, Names to match, identity and PDF pages, the three modes, and *How a source joins the pages*), and [`Development.md`](../../../../Development.md).

### 12 Full-text search of messages

```bash
caixa search "word" --person "Ana Costa" --year 2024 --source WhatsApp
```

- Words from a message come back with the source, the day and a snippet with the words in
  brackets; a phrase in quotes and a prefix (`mar*`) work; accents and case do not matter; an empty
  query returns nothing and no error. In Caixa the find box and an identity's search field use it.

### Then

Run the suites that were run here (the Verification table) on your Mac, and the whole suite if you
wish: `PYTHONUNBUFFERED=1 python -m pytest -q` and `pnpm --dir web test`. Report anything that differs; the project closes when you have read this and tried the pages.

---

## Addendum: round two, one identity system (2026-12-02)

After the maintainer used the box live with the real 2,100 PDFs, round two (D23 to D28, R17, R18;
tickets 20261202-01 to 06) made a PDF's author what it is: **a name found for an identity**, handled
like a name from any other source. The maintainer approved the gates of tickets 01 to 03, agreed the
rewrite of the tests that pinned the old model, and removed the gates for the rest (04 to 06 closed
on their tests, with no published screenshots).

### What was built

- **01** The source is named **PDF** (not Documents) in the All table, the Dashboard card and the
  chart; the card's line counts names.
- **02** Nothing is created for a PDF author. It waits in Names to match until it matches an identity
  (exact name or alias), or you match it, and then takes that identity's category and subcategory.
  **Business is a category**, not a kind: the chips and "Is a person / business" are gone, and what is
  in Business keeps a squarer face. The identities the first import made by itself are told in Names
  to match and go back with `caixa identities cleanup` (asks first; `--dry-run`).
- **03** Every identity is on the index whatever its source: one with only documents is a tile with
  a page, documents are counted in every tile and in every page's total, and a name nobody has
  matched is an **Unrecognized** tile that is named, merged or kept like a handle (service `PDF`).
- **04** The **PDF page is a list of documents**: rows (date, title, identity with its category dot,
  tags) from data pieces, category buttons that count what they show, years, Tags, search and Ask as
  before. No author tiles or pages. **Correct** is on the row.
- **05** **Match all that have a suggestion** in Names to match: only the same name, or the same
  without a company suffix; asks first; each row with Undo.
- **06** This documentation (Collector.md, README.md, Development.md and this addendum).

### Deviations

- Tickets 02 and 03 and 05 were planned and then built in one run each; the plans of 01 and 05 were
  written after the code (the lint did not catch it, the maintainer had asked for the rest to be done
  without stops).
- Correct moved from the author cards to a dialog on the row (the cards no longer exist); the
  maintainer did not object at ticket 04's agreement.
- The category buttons on the PDF page count documents (what a click shows), not identities.
- `web/tests/e2e-pages.test.ts` also pinned an author page; it now checks that none is drawn (same
  agreement as the other author-page tests).

### Issues along the way

| Issue | What we did |
| --- | --- |
| Matching a PDF name left its page undrawn after the first Update | The pages job links the documents first |
| `identities.match_sure` could not be called from the browser (underscore) | Renamed `identities.match.sure`; a test checks every method name |
| The Correct dialog lost what was typed when the known values arrived | Typed fields are kept; the e2e test types at once |
| The row window drew one row too few after a filter | It is placed after the layout settles |

### Verification (full runs, 2026-12-02, in the container, synthetic data only)

| Suite | Result |
| --- | --- |
| Python, Caixa and Chattr (`PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly`) | 2,368 passed, 1 deselected |
| Browser (`cd web && pnpm exec vitest run`) | 326 passed (35 files) |

`mypy` does not run in the container and was not run.

### Testing guide for round two

On the Mac, with `git pull origin 2026-Istanbul/InterfaceUpdates`, `caixa serve --box ~/Our\ Box`,
then **Update the pages** once. Look at each page in light and dark.

1. **The source (01).** Browse ▸ the index, **All**: the table names the source **PDF**; the
   Dashboard card and the chart say PDF too.
2. **Nothing is guessed (02).** Names to match shows a line "… identities were made automatically
   from the names in PDFs": the count should be the ~300 you saw as Unassigned. Choose **Send them
   back to be matched…**, read the question, confirm: they leave the identities and wait as names, with
   the closest identity offered. In Terminal, `caixa identities cleanup --dry-run --box ~/Our\ Box`
   says how many and changes nothing. The chips People / Businesses and "Is a person / business" are
   gone; a Business tile has a squarer face.
3. **Business only as a category (02).** Match the name of a PDF author to an identity you keep in
   Business (Apple, say); **Update the pages**; on the PDF page that document's row has the Business
   dot and the Business button counts it. A name you match to a family member is Family. Nothing
   becomes Business by itself.
4. **Every identity on the index (03).** An identity that has only documents is a tile in All (hover:
   PDF and the count) and has a page; its count is what its page says. A name nobody has matched is
   an **Unrecognized** tile: hover and type a few letters to merge it into an identity, or type a new
   name, then Apply. Drag a tile onto a person to merge. Delete on it says to use Names to match.
5. **The PDF page (04).** Documents ▸ PDF: rows, newest first; the category buttons and the counts on
   them follow the year, Tags (Or / And) and the words typed. Scroll through the 2,100 rows: the page
   stays light. Click a title: the PDF opens over the page; click an identity: its page opens. Hover a
   row, **Correct**: change its title or date; **Update the pages**. Search inside and Ask work as
   before. With the box read-only (`caixa serve --read-only`) there is no Correct. From the folder
   (Safari too) the rows, buttons and filter work.
6. **Match all that have a suggestion (05).** In Names to match, the button says how many; it asks
   first; afterwards each row shows its decision with **Undo**; a name only close to an identity is
   never matched.

### Then

The same as above: run the whole suite on your Mac (`PYTHONUNBUFFERED=1 python -m pytest -q` and
`pnpm --dir web test`) and report anything that differs.
