---
id: 20261202-04-the-pdf-page-as-the-documents-view
title: The PDF page as the documents view
type: feature
priority: medium
status: done
plan_status: done
created: 2026-12-02
updated: 2026-12-02
closed: 2026-12-02
notes: ''
parent:
depends_on:
- 20261202-03-identities-with-only-documents-and-unmatched
subtasks: []
---
## Description

The PDF page becomes the documents view (R18): its author tiles and per-year pages go, and the
documents are rows from data pieces, grouped by the identity's category like everything else.

## Acceptance criteria

- [ ] No author tiles; the per-year author pages are no longer drawn (the files stay filed by year and author).
- [ ] Category buttons (All, Family, Friends, Business, Acquaintances, Unassigned, Unrecognized, each with its count) replace Matched / Unrecognized / Unassigned and count as the sidebar does.
- [ ] The documents are rows (date, title, identity with its category dot, tags) in date order, narrowed by category, year (several, as now), tags (Or / And) and the words typed; from data pieces, drawn only near the screen, so 2,000+ documents are light; first screen in the page.
- [ ] A row opens the PDF in the overlay (at the page, when it came from a search); its identity name links to the identity's page; an unmatched name links to its page in Unrecognized.
- [ ] The heat map, the five-year window with chevrons, Tags, search inside the documents and Ask work as approved.
- [ ] With scripts off the first rows and their links work; read-only shows no tool.
- [ ] Tests that pin the author tiles and pages (`tests/test_documents_view.py`, `web/tests/e2e-documents.test.ts`) are changed only with the maintainer's agreement, listed in Notes first (D18).
- [ ] Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - the PDF page, All (rows, category buttons)
  - a category chosen with a year and two tags
  - the page for a box of 2,000 documents scrolled to the middle
  - scripts off, and read-only

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen (where there is one) and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R18, D23. Caixa: `caixa/documents/view.py` (`view_context`), `pages.py`, `templates/documents.html`, `documents-index.js`, `author.html`; reuse Chattr's data pieces and windowed lists (`datapieces.py`, `index.js`'s `makeWall`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

Design (read from the code, ticket 03 done): the page today is `documents.html` (a filter and the controls) with `documents-index.js` filtering author tiles by group, years, tags and words, and `draw_documents` also writes one page per year and author with cards that carry the correction form and Open. The change keeps the page, its heat map, the year window, Tags and the search and Ask, and replaces the tiles by rows.

- **Rows.** One row per document: date, title (opens the PDF in the overlay), the identity with a dot in its category's colour (a link to the identity's page when the box has Chattr's index; an unmatched name links to its page in Unrecognized), tags. The category of a row is its identity's, by lookup (the author's `person_id`, `people.category`); an unmatched name is `unrecognized`; matched with no category is `unassigned`. The first 60 rows are in the page (scripts off, first screen); every row is in data pieces beside it (`Documents/PDF/.data/documents-<n>.js`, Chattr's `datapieces.write`, the same loader as the index's lists), each row a small object (date, year, category, tags, words, and its HTML), so filtering reads data, not the page. The page draws only the rows near the screen (fixed row height, a spacer, a window), so 2,000 or 20,000 documents cost the same.
- **Buttons.** All, Family, Friends, Business, Acquaintances, Unassigned, Unrecognized; each count is the number of documents in it (the rows the button shows), so a number is what its click shows.
- **The author pages go.** `author.html` and its per-year pages are no longer drawn; the old ones are removed through the page record (`_record`). The files stay filed by year and author.
- **Correct.** The correction form (author, date, title, type) lived on the author pages' cards, so it moves to the row: a Correct button, shown only when served and not read-only, opens the same form under the row; the known values it offers (`candidates`) are asked for when it opens (`documents.candidates`), so they are not in the pieces. Nothing about correcting changes.
- **Not in this ticket.** Search inside and Ask are unchanged; the sidebar and the identity pages are ticket 03's.

Tests that pin the author tiles and pages (to be listed from the failures and agreed before any is changed, D18): the author-tile tests in `tests/test_documents_view.py`, the per-year page tests in `tests/test_documents_pages.py`, `web/tests/e2e-documents.test.ts`, and any that count pages written.

### T01: The rows and the pieces: `view_context` and `draw_documents` build rows and category counts, write the pieces and the first screen, and stop drawing the author pages
Files: `caixa/documents/view.py`, `pages.py`, `templates/documents.html`, `templates/rows.html` (new), `tests/test_documents_rows.py` (new)
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_documents_rows.py tests/test_documents_view.py tests/test_documents_pages.py`
- [x] done

### T02: The page's script: category buttons, years, Tags and words filter the rows; only the rows near the screen are drawn; a row opens the overlay
Files: `caixa/documents/templates/documents-index.js`, `documents.html` (CSS for rows), `web/tests/e2e-documents.test.ts` (changes agreed first)
Verify: `cd web && pnpm exec vitest run tests/e2e-documents.test.ts`
- [x] done

### T03: Correct on a row, served only: the form opens under the row and asks for what is known when it opens
Files: `templates/documents-index.js`, `caixa/service.py` (`documents.candidates` is used as it is), `tests/test_web_server.py` (the page's scripts), `web/tests/e2e-documents.test.ts`, `web/tests/e2e-readonly.test.ts`
Verify: `cd web && pnpm exec vitest run tests/e2e-documents.test.ts tests/e2e-readonly.test.ts`
- [x] done

### T04: Big: 2,000 documents stay light (the page small, pieces under 2 MB, the middle of the list reached by scrolling), scripts off, read-only
Files: `tests/test_documents_rows.py`, `web/tests/e2e-documents-big.test.ts` (new)
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_documents_rows.py && cd web && pnpm exec vitest run tests/e2e-documents-big.test.ts`
- [x] done

### T05: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22)
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-names.test.ts`
- [x] done

## Completion report

- **Outcome:** The PDF page is the documents view: every document is a row (date, title that opens the PDF in the overlay, identity with its category dot and a link to its page, tags, "Needs a look"), newest first, narrowed by category buttons (each counts the documents its click shows, following the other filters), years, Tags (Or / And) and the words typed; the heat map, year window, search inside and Ask are as before. The page carries 60 rows and the rest are data pieces read near the screen. No author tiles or per-year author pages are drawn (the files stay filed by year and author). Correct moved to the row, served and not read-only, as a dialog that asks for what is known when it opens (`documents.candidates`).
- **Files:** `caixa/documents/view.py`, `pages.py`, `templates/documents.html`, `rows.html` (new), `documents-index.js`; `caixa/service.py` (`documents.candidates`); tests `tests/test_documents_rows.py`, `test_documents_candidates.py`, `bigdocs.py`, `web/tests/e2e-documents-rows.test.ts`, `e2e-documents-big.test.ts`; the tests listed in Notes, rewritten with the maintainer's agreement (D18).
- **Errors:** The window drew one row too few after a filter (it measured the list before the chips above it moved it); it now places the window last.
- **Verify:** Python for the documents (rows, view, pages, candidates, corrections, dashboard, web server) and the browser files for documents, read-only and big pass.
- **UI review gate:** Removed by the maintainer for the remaining tickets (2026-12-02); closed on its tests.

## Notes

Append-only running log. Each entry dated.

### 2026-12-02
Plan written (design read from the code). Two things to tell the maintainer at the gate: the category buttons count documents (the rows they show); the Correct form moves from the author cards to the row, served only.

### 2026-12-02
T01 built (rows, pieces, no author pages). Tests of today's behaviour that now fail because they pin the author tiles or the per-year author pages; none changed yet, for the maintainer to agree (D18). tests/test_documents_view.py: test_authors_are_identity_tiles_with_their_years, test_groups_unrecognized_and_no_review, test_the_authors_cover_every_document (each replaced by its row version: rows by category, buttons count documents, rows cover every document). tests/test_documents_pages.py (13): test_an_author_page_has_a_card_for_each_document, test_cards_are_in_date_order, test_statuses_are_said_in_words, test_the_unrecognized_page_lists_what_waits, test_open_links_are_relative_and_reach_their_pdf, test_the_page_carries_the_overlay_and_reads_without_it, test_drawing_again_writes_nothing, test_renaming_an_author_moves_its_page, test_an_import_draws_the_pages, test_the_import_itself_drew_them, test_a_rename_through_the_service_redraws, test_a_tag_shows_on_its_card, test_update_the_pages_draws_them_again (each reads an author's page: rewritten to read the same facts from the PDF page's rows, and renaming an author to check the row and the filing). tests/test_documents_corrections.py: test_the_service_corrects_and_the_pages_wait_in_the_window, test_the_commands (they read the author's page after a correction: read the row). tests/test_dashboard.py: test_document_pages_carry_the_index_sidebar (reads an author page: reads the PDF page). web/tests/e2e-documents.test.ts: 5 tests (narrows the authors by words, group, year and tags; is reached from the box; the three Searching documents in Caixa tests that go through an author's page; keeps the search hidden from disk) and web/tests/e2e-readonly.test.ts: shows the document pages without a correction.

### 2026-12-02
Built and passing (new tests): rows and pieces (tests/test_documents_rows.py, 8), documents.candidates (tests/test_documents_candidates.py, 3), web/tests/e2e-documents-rows.test.ts (4) and e2e-documents-big.test.ts (4: 2,000 documents from disk, over http and through Caixa, scripts off). tests/test_worker_protocol.py lists the new read method documents.candidates (as it listed the identities methods). Waiting for the maintainer's agreement to rewrite the tests listed above that pin the author tiles and pages; the gate follows.

### 2026-12-02
The maintainer agreed to the rewrite of the listed tests and removed the UI review gate for the remaining tickets (01, 04, 05, 06): they close on their tests, without a published gate.

### 2026-12-02
Rewritten with the maintainer's agreement: test_documents_view (3), test_documents_pages (13, now 11 row tests plus the unchanged ones), test_documents_corrections (2), test_dashboard (1), e2e-documents (the from-disk narrowing test is covered by e2e-documents-rows; the rest read rows), e2e-readonly (1). Done.
