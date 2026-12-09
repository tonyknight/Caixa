---
hierarchy:
- Istanbul
- InterfaceUpdates
last_reviewed: 2026-12-09
status: complete
origin_branch: working
execute_branch: working
---

# InterfaceUpdates Completion

Focus: The approved design applied onto the box's existing pages (Chattr's index and person pages, Caixa's document pages): a dashboard of fixed-size cards, the sidebar regrouped, identities with kinds, identity pages with their filters in a left bar and one calendar, Names to match, find, and an index that stays small, from disk and with Caixa running

Verify command (Requirements *Testing requirements*): **`(not named in Requirements)`**

---

## Tickets

### 20261130-01-the-pdfs-on-today-s-index — The PDFs on today's index

- **Outcome:** - **A box with messages:** after an import job, when the index is Chattr's and the PDF count
- **Files:** `caixa/documents/view.py` (`pdf_count`, `shown_count`, `chattrs_index`),
- **Errors:** - The first `chattrs_index` read only 4 KB, but Chattr's `<body>` comes some 20 KB in, after its
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_documents_view.py

### 20261130-02-migration-8-identity-kinds-roles-and-found-names — Migration 8: identity kinds, roles and found names

- **Outcome:** - **Migration 8:** `people.kind` (`person`, `business`, `organization`; default `person`).
- **Files:** `caixa/schema.py`, `caixa/master.py`, `caixa/documents/people.py`,
- **Errors:** none.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_schema.py

### 20261130-03-authors-as-identities — Authors as identities

- **Outcome:** - **`caixa/identities/`** (new): `fold`, `KINDS`, and `authors.py`.
- **Files:** new `caixa/identities/__init__.py` and `caixa/identities/authors.py`;
- **Errors:** a test helper read `people.list` as a list (it is `{"people": […]}`); fixed in the
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_authors.py

### 20261130-04-tags-in-file-names-linked-to-identities — Tags in file names linked to identities

- **Outcome:** - **`identities.tags.sync_tags`** runs in `link_documents`, after `sync_authors`. For every
- **Files:** new `caixa/identities/tags.py`; `caixa/documents/people.py`; new
- **Errors:** - `person_links` had its two role placeholders written out, and a third role made its query
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_tags.py

### 20261130-05-found-names-service-and-cli — Found names: service and CLI

- **Outcome:** - **`identities.names.list_names`** gives each found name with its item count, the identity it
- **Files:** new `caixa/identities/names.py`; `caixa/service.py`, `caixa/cli.py`; new
- **Errors:** - Two decisions return nothing, so the decision callable's type is
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_names.py

### 20261130-22-hot-fix-documents-are-read-and-embedded-by — Hot fix: documents are read and embedded by several workers at once

- **Outcome:** - **`caixa/parallel.py`, `in_parallel`:** asks on up to N threads, saves on the caller's
- **Files:** new `caixa/parallel.py`; `caixa/documents/enrich.py` (`_ask_model`,
- **Errors:** two tests counted the stop's failures one at a time (exactly 2). With several
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_parallel.py

### 20261130-23-every-long-job-uses-the-workers-setting — Every long job uses the Workers setting

- **Outcome:** - **`in_parallel(..., processes=True)`** asks in spawned processes, for the computer's own
- **Files:** `caixa/parallel.py`, `caixa/documents/reprocess.py`, `caixa/summaries.py`,
- **Errors:** the reprocess test read `workers` as a keyword, while it was passed positionally;
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_parallel.py

### 20261201-01-the-sidebar-regrouped — The sidebar regrouped

- **Outcome:** Chattr's index sidebar is regrouped as Dashboard / Caixa (All, Unrecognized, Unassigned) / Identities (the four categories and their subcategories) / Collections (Group Texts, Mail with accounts and labels, Documents ▸ PDF). Chevrons, colour dots, folding state, subcategory tools and drag and drop are unchanged. "Conversations" is no longer a sidebar heading; nothing shows for a source the box does not hold. The Dashboard entry shows All's content until ticket 02.
- **Files:** `tools/chattr/src/chattr/templates/index.html`, `index.js`; `tools/chattr/tests/test_render_pages.py` (one new test, no existing test changed); screenshots under the artifact the screenshots were published as (they were removed from the repository, D22).
- **Errors:** none open. Existing assertions on the Documents heading and PDF link were kept satisfied by styling them as a quiet label under Collections.
- **Verify:** Chattr suite 917 passed; Caixa index tests 32 passed; e2e (categories, people, browse, documents, sort-mail, clean-mail) 21 passed; all unmodified.

### 20261201-02-the-dashboard — The dashboard

- **Outcome:** The index opens on a Dashboard view: four totals, one "Across the years" timeline by source (years with 10 items or fewer left out, counted under the chart), one card per source the box holds, identities by category with colour circles, Needs you and Recently added. Documents (PDF) are a source like the others: a card, a colour in the timeline, a row in All's source table and a part of the totals. All keeps its numbers and table, with the Mail card saying "N accounts" in one line. The sidebar's PDF link, which the sidebar script swallowed, opens its page.
- **Files:** Chattr: `pages.py` (`_overview`, `_extra_source`, `_stats`), `commands.py`, `templates/index.html`, `index.js`, `page.html`, `mail.html`, `conversation.html` (back links to `#all`), `tests/test_render_pages.py`. Caixa: `caixa/dashboard.py`, `caixa/collectors/chattr.py`, `tests/test_dashboard.py`, `tests/test_mail_pages.py`. Browser tests: `web/tests/e2e-categories.test.ts`, `e2e-browse.test.ts`.
- **Errors:** none open. Tests changed with the maintainer's agreement (2026-12-01): the index opens on the Dashboard, so seven browser tests click All first; the "← All people" links go to `index.html#all` (one Chattr string); the mail card line (one assertion). New tests: the Dashboard, documents as a source, the timeline filter, the sidebar link not swallowed.
- **Verify:** Chattr 921 passed; Caixa dashboard, mail-pages and documents-view 28 passed; browser tests (categories, people, browse, documents, sort-mail, clean-mail) 22 passed.

### 20261201-03-kinds-on-the-index — Kinds on the index

- **Outcome:** Kinds reach the index (square faces for businesses; People and Businesses chips on All and Unassigned only; Kind buttons when served).
- **Files:** tools/chattr pages.py, index.html, index.js, tiles.css; caixa/dashboard.py, service.py (people.kind); tests.
- **Errors:** The maintainer asked for the chips to go from category views and for 'All kinds' to go (2026-12-01); done.
- **Verify:** Chattr 924 passed; Caixa relevant files 91 passed; browser 24 passed.

### 20261201-04-the-filter-sort-and-letter-rail — The filter, sort and letter rail

- **Outcome:** Filter by name, handle or alias; sort by name, most items or latest; letter rail; tile text sizes.
- **Files:** tools/chattr pages.py, index.html, index.js, tiles.css; tests.
- **Errors:** Variable-name collisions in index.js (typed, matches, bar) found and renamed.
- **Verify:** Chattr 924 passed; browser 24 passed.

### 20261201-05-the-index-s-long-lists-as-data — The index's long lists as data

- **Outcome:** The index's long lists (people, groups, mail) keep their first screen in index.html and the rest in hidden .data/*.js pieces, loaded by script tag from disk and by fetch when served; only the rows near the screen are on the page.
- **Files:** tools/chattr datapieces.py, pages.py, templates (tiles.html, index.html, index.js); caixa/reset.py; tests (test_data_pieces, e2e-big, bigbox.py).
- **Errors:** Big mail rows and heading were first drawn differently from the old list and fixed after comparing before/after; the sidebar's mail counts gained thousands separators. e2e 'merges by dropping one person onto another' cannot run in forced-window mode (it drops onto a tile not in the current view).
- **Verify:** Chattr 933 passed; relevant Caixa files 155 passed; browser 34 passed.

### 20261201-06-the-identity-page — The identity page

- **Outcome:** The identity page: left bar, chips, one calendar by month, documents as entries, content search, served tools (Rename, Merge into…, Names and handles, Is a person/business).
- **Files:** tools/chattr page.html, person.js, pages.py; caixa/service.py (people.names), documents/people.py; tests.
- **Errors:** Merge and Names and handles were missing at the first gate; built after approval (people.names added). Five tests of the old page replaced with the maintainer's agreement: three in tools/chattr/tests/test_render_pages.py, one in tests/test_mail_pages.py, one in web/tests/e2e-browse.test.ts. tests/test_worker_protocol.py's two method lists lacked people.kind and search.text; fixed.
- **Verify:** Chattr 924 passed; Caixa relevant files 91 passed; browser 24 passed.

### 20261201-07-the-pdf-page — The PDF page

- **Outcome:** The PDF page as the approved mockup: sidebar, one heat map by month with year labels, author tiles, years window with chevron popups and multi-select, Tags with Or/And switch, search and Ask when served.
- **Files:** caixa/documents (view.py, pages.py, sidebar.py, templates), tools/chattr shared sidebar parts; tests.
- **Errors:** Old-page tests replaced with the maintainer's agreement (e2e-documents, four in test_documents_view).
- **Verify:** Chattr 924 passed; Caixa relevant files 91 passed; browser 24 passed.

### 20261201-08-names-to-match-the-view — Names to match, the view

- **Outcome:** Names to match as a view of the index, served only: sidebar entry under Unrecognized, Needs row, tabs by source, table with Match and one field, decided rows with Undo, one count kept equal everywhere.
- **Files:** caixa/identities/names.py, service.py (identities.new name), dashboard.py; tools/chattr pages.py, sidebar.html, index.html, index.js; document.js; tests (test_identities_names, test_dashboard, test_render_pages, e2e-names).
- **Errors:** A .cell class clash with the tiles' cells; tab counts lagged the sidebar after a decision; both fixed.
- **Verify:** Chattr 933 passed; relevant Caixa files 155 passed; browser 34 passed.

### 20261201-09-find — Find

- **Outcome:** A find box at the top of the sidebar on the index and the document pages: from disk it finds names, other names and addresses, titles and tags in a find index in pieces by first letter (only the letter typed loads); served it also looks inside messages, mail and documents and says what each result is; with scripts off it does not show.
- **Files:** tools/chattr find.py, datapieces.py, pages.py, templates (find.js, sidebar.html/css, index.html); caixa/dashboard.py (find), textsearch.py, web.py (PAGE_SCRIPTS), documents/sidebar.py and templates; tests (test_find, e2e-find).
- **Errors:** The sidebar piece for the document pages was first written before the find flag was set; fixed. Two tests of today's behaviour changed with the maintainer's agreement: test_nothing_in_the_box_is_named_by_a_hash allows .data; test_page_script_hashes… reads web.PAGE_SCRIPTS.
- **Verify:** Chattr 940 passed; relevant Caixa files 226 passed; browser 51 passed.

### 20261201-10-read-only-and-both-modes-end-to-end — Read-only and both modes, end to end

- **Outcome:** box.status says read_only; a box opened with caixa serve --read-only shows no tool on any page (a caixa-mode cookie the page scripts read) while reading and searching still work; every page opens from disk, served and served read-only without a script error; with scripts off first screens and links work; the gates' approved details kept as checks.
- **Files:** caixa/box.py, web.py, serve.py; tools/chattr index.js, person.js; caixa/documents document.js, document-edit.js; web/tests (e2e-readonly, e2e-pages, e2e-approved, e2e-support); tests (test_web_server, test_serve, test_repository_hygiene).
- **Errors:** caixa serve lost its link line when a job was running as the box opened (a job takes over sys.stdout); fixed with its own test.
- **Verify:** Chattr 940 passed; relevant Caixa files 226 passed; browser 51 passed.

### 20261201-11-documentation-and-the-testing-guide — Documentation and the testing guide

- **Outcome:** README (the table and "The box's pages"), the box README a new box gets, `docs/Documentation/Collector.md` (the index, `.data/`, find, Names to match, identity and PDF pages, the three modes, and *How a source joins the pages*), Development.md (timeline, the project with *What went wrong*, issues, patterns, where things stand, next) and the project's completion report with its testing guide, Safari first.
- **Files:** `README.md`, `Development.md`, `docs/Documentation/Collector.md`, `caixa/box.py`, `docs/ai/Istanbul/InterfaceUpdates/(2026-12-02) InterfaceUpdates Completion.md`, `tools/chattr/src/chattr/pages.py` (the overview docstring).
- **Errors:** none.
- **Verify:** `tests/test_service_box.py` and `tests/test_repository_hygiene.py` pass; `bora dev lint` clean. Test counts in Development.md say plainly that the full suite was not run.

### 20261201-12-full-text-search-of-messages — Full-text search of messages

- **Outcome:** Messages and mail are searchable by their text: migration 9 adds `items_fts` (accents and case aside, phrases, prefixes), the read-only service method `search.text` (identity, years, sources, limit; a snippet with the words found in brackets) and `caixa search TEXT [--person NAME] [--year Y] [--source S]`. Documents keep their own index; Find (ticket 09) and the identity page's search field (ticket 06) use this.
- **Files:** `caixa/schema.py`, `caixa/textsearch.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_textsearch.py`.
- **Errors:** none open. Not done: a size line in `caixa doctor`. A prefix matching nearly every item is slow (2 s at 400,000 items).
- **Verify:** `tests/test_textsearch.py` 7 passed; master, schema, service and CLI tests 118 passed; the speed measured on a synthetic 400,000-item database (see the criteria). No screen changed. A separate review pass (`bora-review`) was not run.

### 20261202-01-the-source-named-pdf — The source named PDF

- **Outcome:** The source is named PDF (not Documents) in the All table, the Dashboard card and the chart's legend; the sidebar group stays Documents. The card's line counts the names found in PDFs ("PDF · 7 names"), the identity wording of round two.
- **Files:** `caixa/dashboard.py`; Chattr `pages.py` (the program using Chattr gives the source's name); `tests/test_dashboard.py`.
- **Errors:** None found; the card's line said "authors" until the identity work (tickets 02 to 04) changed the word.
- **Verify:** `tests/test_dashboard.py` and Chattr's tests pass; the browser files for categories, people, browse, documents and names pass.

### 20261202-02-names-match-nothing-is-guessed — Names match, nothing is guessed

- **Outcome:** A PDF author is a name found for an identity: nothing is created for it, and it waits in Names to match until it matches an identity by exact name or alias, or the owner matches it. Business is only the Business category (or a subcategory); the kind chips, "Is a person / Is a business" and `people.kind` are gone. The identities the first import made automatically are sent back to be matched by `caixa identities cleanup` (asks first; `--dry-run` says how many) or from the banner in Names to match.
- **Files:** `caixa/identities/authors.py`, `cleanup.py` (new), `caixa/service.py`, `caixa/cli.py`, `caixa/dashboard.py`, `caixa/documents/pages.py`, `view.py`, `caixa/collectors/chattr.py`; Chattr `pages.py`, `templates/index.js`, `index.html`, `tiles.html`, `page.html`, `person.js`; tests as agreed (D18) and listed in the ticket Notes.
- **Errors:** The clean-up report said "identitys" (fixed, with a test). The dashboard was one import behind after an import (fixed earlier in the round).
- **Verify:** Python suite, Chattr 940, browser 317, all green after the agreed test changes.

### 20261202-03-identities-with-only-documents-and-unmatched — Identities with only documents, and unmatched names, on the index

- **Outcome:** Every identity is on the index whatever its source. Chattr draws identities with no messages (`extra_people`): tile, page, documents as entries. Documents are counted in every tile and page total, by source. An unmatched PDF name is an Unrecognized tile that is named, merged or kept like a handle (`people.link`, `people.join` and `people.delete` with the service `PDF`).
- **Files:** Chattr `render.py` (`Renderer.add_people`), `pages.py` (`_card`, `_message_page`, `_extra_people`, workers), `templates/index.js` (delete guard); Caixa `documents/people.py` (`extra_people`, `identity_documents`, `person_links` for pending names, `link_documents(announce)`), `dashboard.py`, `service.py`, `collectors/chattr.py`; tests `tools/chattr/tests/test_extra_people.py`, `tests/test_extra_people.py`, `tests/test_service_pdf_names.py`, `web/tests/e2e-names.test.ts`.
- **Errors:** Matching a PDF name left its page undrawn after the first Update and one change waiting (documents were linked after the pages were drawn); the job now links them first.
- **Verify:** Python (areas touched) 576, Chattr 950, browser (categories, people, browse, documents, names, find, big) all green; no existing test changed.

### 20261202-04-the-pdf-page-as-the-documents-view — The PDF page as the documents view

- **Outcome:** The PDF page is the documents view: every document is a row (date, title that opens the PDF in the overlay, identity with its category dot and a link to its page, tags, "Needs a look"), newest first, narrowed by category buttons (each counts the documents its click shows, following the other filters), years, Tags (Or / And) and the words typed; the heat map, year window, search inside and Ask are as before. The page carries 60 rows and the rest are data pieces read near the screen. No author tiles or per-year author pages are drawn (the files stay filed by year and author). Correct moved to the row, served and not read-only, as a dialog that asks for what is known when it opens (`documents.candidates`).
- **Files:** `caixa/documents/view.py`, `pages.py`, `templates/documents.html`, `rows.html` (new), `documents-index.js`; `caixa/service.py` (`documents.candidates`); tests `tests/test_documents_rows.py`, `test_documents_candidates.py`, `bigdocs.py`, `web/tests/e2e-documents-rows.test.ts`, `e2e-documents-big.test.ts`; the tests listed in Notes, rewritten with the maintainer's agreement (D18).
- **Errors:** The window drew one row too few after a filter (it measured the list before the chips above it moved it); it now places the window last.
- **Verify:** Python for the documents (rows, view, pages, candidates, corrections, dashboard, web server) and the browser files for documents, read-only and big pass.

### 20261202-05-names-to-match-match-all-that-have-a-suggestion — Names to match: match all that have a suggestion

- **Outcome:** Names to match has **Match all that have a suggestion (N)**, N being the names of the tab chosen whose best match is the same name or the same without a company suffix. It asks first, saying how many; it never matches a close name or one found by shared items; each matched row shows its decision with Undo; the sidebar, tabs, footer and Needs you keep one count. What is matched takes the identity's category by lookup. It shows only in Caixa's served page (the view is not on disk or in a read-only box).
- **Files:** `caixa/identities/names.py` (`match_sure`, `sure`), `caixa/service.py` (`identities.match.sure`), Chattr `index.js` and `index.html`; tests `tests/test_names_match_sure.py`, `tests/test_web_server.py`, `web/tests/e2e-names.test.ts`, `tests/test_worker_protocol.py` (the new write method listed).
- **Errors:** The first method name had an underscore, which the web server refuses; it is `identities.match.sure`, and a test now checks every method name can be asked for over the web.
- **Verify:** The Python tests above, `web/tests/e2e-names.test.ts` and Chattr's tests pass.

### 20261202-06-documentation-for-round-two — Documentation for round two

- **Outcome:** Collector.md says every source's names are matched the same way and how a source passes its identities with no messages and its found names (`extra_people`, `identity_documents`); it describes the PDF page as the documents view, Match all that have a suggestion and the clean-up. Development.md records round two; the completion report has an addendum with its testing guide (tickets 01 to 05, the clean-up included) and the full suite runs.
- **Files:** `docs/Documentation/Collector.md`, `README.md`, `Development.md`, the completion report.
- **Errors:** None.
- **Verify:** Python 2,368 passed and browser 326 passed (full runs, 2026-12-02).

---

## Errors and deviations

- **20261130-01-the-pdfs-on-today-s-index**: - The first `chattrs_index` read only 4 KB, but Chattr's `<body>` comes some 20 KB in, after its
- **20261130-02-migration-8-identity-kinds-roles-and-found-names**: none.
- **20261130-03-authors-as-identities**: a test helper read `people.list` as a list (it is `{"people": […]}`); fixed in the
- **20261130-04-tags-in-file-names-linked-to-identities**: - `person_links` had its two role placeholders written out, and a third role made its query
- **20261130-05-found-names-service-and-cli**: - Two decisions return nothing, so the decision callable's type is
- **20261130-22-hot-fix-documents-are-read-and-embedded-by**: two tests counted the stop's failures one at a time (exactly 2). With several
- **20261130-23-every-long-job-uses-the-workers-setting**: the reprocess test read `workers` as a keyword, while it was passed positionally;
- **20261201-01-the-sidebar-regrouped**: none open. Existing assertions on the Documents heading and PDF link were kept satisfied by styling them as a quiet label under Collections.
- **20261201-02-the-dashboard**: none open. Tests changed with the maintainer's agreement (2026-12-01): the index opens on the Dashboard, so seven browser tests click All first; the "← All people" links go to `index.html#all` (one Chattr string); the mail card line (one assertion). New tests: the Dashboard, documents as a source, the timeline filter, the sidebar link not swallowed.
- **20261201-03-kinds-on-the-index**: The maintainer asked for the chips to go from category views and for 'All kinds' to go (2026-12-01); done.
- **20261201-04-the-filter-sort-and-letter-rail**: Variable-name collisions in index.js (typed, matches, bar) found and renamed.
- **20261201-05-the-index-s-long-lists-as-data**: Big mail rows and heading were first drawn differently from the old list and fixed after comparing before/after; the sidebar's mail counts gained thousands separators. e2e 'merges by dropping one person onto another' cannot run in forced-window mode (it drops onto a tile not in the current view).
- **20261201-06-the-identity-page**: Merge and Names and handles were missing at the first gate; built after approval (people.names added). Five tests of the old page replaced with the maintainer's agreement: three in tools/chattr/tests/test_render_pages.py, one in tests/test_mail_pages.py, one in web/tests/e2e-browse.test.ts. tests/test_worker_protocol.py's two method lists lacked people.kind and search.text; fixed.
- **20261201-07-the-pdf-page**: Old-page tests replaced with the maintainer's agreement (e2e-documents, four in test_documents_view).
- **20261201-08-names-to-match-the-view**: A .cell class clash with the tiles' cells; tab counts lagged the sidebar after a decision; both fixed.
- **20261201-09-find**: The sidebar piece for the document pages was first written before the find flag was set; fixed. Two tests of today's behaviour changed with the maintainer's agreement: test_nothing_in_the_box_is_named_by_a_hash allows .data; test_page_script_hashes… reads web.PAGE_SCRIPTS.
- **20261201-10-read-only-and-both-modes-end-to-end**: caixa serve lost its link line when a job was running as the box opened (a job takes over sys.stdout); fixed with its own test.
- **20261201-11-documentation-and-the-testing-guide**: none.
- **20261201-12-full-text-search-of-messages**: none open. Not done: a size line in `caixa doctor`. A prefix matching nearly every item is slow (2 s at 400,000 items).
- **20261202-01-the-source-named-pdf**: None found; the card's line said "authors" until the identity work (tickets 02 to 04) changed the word.
- **20261202-02-names-match-nothing-is-guessed**: The clean-up report said "identitys" (fixed, with a test). The dashboard was one import behind after an import (fixed earlier in the round).
- **20261202-03-identities-with-only-documents-and-unmatched**: Matching a PDF name left its page undrawn after the first Update and one change waiting (documents were linked after the pages were drawn); the job now links them first.
- **20261202-04-the-pdf-page-as-the-documents-view**: The window drew one row too few after a filter (it measured the list before the chips above it moved it); it now places the window last.
- **20261202-05-names-to-match-match-all-that-have-a-suggestion**: The first method name had an underscore, which the web server refuses; it is `identities.match.sure`, and a test now checks every method name can be asked for over the web.
- **20261202-06-documentation-for-round-two**: None.

---

## Testing guide for human testers

Run `(not named in Requirements)` first and confirm it passes, then walk through each
ticket below by hand.

### 20261130-01-the-pdfs-on-today-s-index — The PDFs on today's index

- Try: After a PDF import, `index.html` links **Documents ▸ PDF** with its count, with no message import or full redraw.
- Try: After document changes are drawn (**Update the pages** with document corrections waiting), the count is current.
- Try: A box with no messages imported yet still gets an index that links the PDFs.
- Try: A PDF import that adds nothing leaves the index as it is.

### 20261130-02-migration-8-identity-kinds-roles-and-found-names — Migration 8: identity kinds, roles and found names

- Try: `people.kind` exists (`person`, `business`, `organization`), defaulting to `person`.
- Try: `item_people.role` accepts `author` and `named`; existing rows keep their roles; documents' author links move from `sender` to `author`.
- Try: `found_names` and `found_name_items` exist as the Requirements' Data model says.
- Try: The migration runs on an existing box and on a new one; a box at version 8 opens with the new code only.

### 20261130-03-authors-as-identities — Authors as identities

- Try: After an organized import, each author read from a file name is an identity: a business, or the person of that name when one exists.
- Try: A model-found author is a pending found name (`author`), with its documents in `found_name_items`.
- Try: Matching an author to an identity links its documents with the role `author` and moves its folder to the identity's name, recorded for undo.
- Try: Renaming or merging an identity refiles the documents of the authors linked to it.
- Try: A match is remembered as an alias of the identity and in author knowledge; the next import links by itself.

### 20261130-04-tags-in-file-names-linked-to-identities — Tags in file names linked to identities

- Try: A tag that matches an identity's name or alias links the item with the role `named`.
- Try: Any other tag is a found name with the source `filename_tag`, linked to its items.
- Try: Such tags do not count in **Needs you**.
- Try: An identity created or renamed later picks up the items whose tags name it, at the next update.

### 20261130-05-found-names-service-and-cli — Found names: service and CLI

- Try: `identities.names` lists pending found names by source, with item counts, the best match and its reason (same normalized name, an alias, a company suffix removed, names that occur together).
- Try: `identities.match`, `identities.new` (with a kind), `identities.tag` and `identities.undo` work and link or unlink the items at once.
- Try: `caixa identities names|match|new|tag` do the same from the command line.
- Try: A decision is remembered: the next import applies it, and a name kept as a tag is not offered again.

### 20261130-22-hot-fix-documents-are-read-and-embedded-by — Hot fix: documents are read and embedded by several workers at once

- Try: Documents are read by as many model calls at once as the Workers setting, whatever the
- Try: What is read is saved, reconciled and filed one document at a time, as each answer comes;
- Try: Stopping after failures in a row, cancelling, and a document's own error behave as before.
- Try: A document with an organized name skips the type's call, and the second look when its name
- Try: Embedding runs as many documents at once as the Workers setting, saving one at a time.
- Try: The rule is recorded: Requirements D15 and AGENTS.md.

### 20261130-23-every-long-job-uses-the-workers-setting — Every long job uses the Workers setting

- Try: Summaries and translations with a local endpoint use the Workers setting.
- Try: `documents reprocess` OCRs as many documents at once as the Workers setting, saving one at
- Try: The dry run's two imports run at the same time.
- Try: Each is shown by a test that counts work overlapping, as in `20261130-22`.

### 20261201-01-the-sidebar-regrouped — The sidebar regrouped

- Try: The sidebar reads: **Dashboard**; **Caixa**: All, Unrecognized, Unassigned; **Identities**: Family, Friends, Business, Acquaintances with their subcategories; **Collections**: Group Texts (was Groups), Mail with its accounts and labels, Documents ▸ PDF (from Caixa's links).
- Try: The heading "Conversations" is gone; nothing is shown for sources the box does not hold (D17).
- Try: Chevrons, colour dots, folding state remembered, subcategory tools and drag and drop work as today.
- Try: The sidebar is a template part Chattr renders on the index and that Caixa can render on its document pages (used in the PDF ticket).
- Try: Dashboard is the first entry; until the dashboard ticket it opens All as today.
- Try: Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261201-02-the-dashboard — The dashboard

- Try: Four totals: items, identities, size on disk, years. Documents count as items, and their files as files.
- Try: Documents (PDF) appear as a source wherever sources do, when the box holds PDFs: its own card, its colour in the timeline, and a row in the All view's source table (items, files, size, first and last date) beside Mail and the messaging sources; the totals include them.
- Try: One timeline across the years, by source, on one scale.
- Try: One card per collection the box holds, all the same size whatever they hold (count, a short line, a sparkline, the identities with the most items). No card for a source not imported.
- Try: Identities by category and kind (person, business): counts only, never names.
- Try: Needs you: names to match and identities to sort, each a link; their buttons only when served.
- Try: Recently added: the last five imports that added something (D13).
- Try: All, the categories and the other views are unchanged.
- Try: Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261201-03-kinds-on-the-index — Kinds on the index

- Try: Kinds reach Chattr from the master (like `categories`); Chattr on its own treats everyone as a person.
- Try: Square faces for businesses; each tile keeps its own colour.
- Try: Kind chips: People and Businesses, only for kinds the box holds, shown on All and Unassigned (the maintainer's change: not inside categories, no "All kinds"); pressing an active chip clears it.
- Try: Served: with a selection, **Kind** sets person or business (`people.kind`; a stored `organization` value shows as business, D19), and the change waits for Update the pages as other changes do.
- Try: Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261201-04-the-filter-sort-and-letter-rail — The filter, sort and letter rail

- Try: A filter by name, handle or alias narrows the current view as you type.
- Try: Sort by name, most items or latest.
- Try: A letter rail on the right jumps to the first name of a letter.
- Try: Tile text: the name larger than the items-and-years line beneath it; the hover breakdown by source kept.
- Try: Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261201-05-the-index-s-long-lists-as-data — The index's long lists as data

- Try: Pieces of at most 2 MB, each `Caixa.piece({...});`, in a hidden `.data/` folder beside `index.html`, written only when changed.
- Try: From disk they load by script tag; served, by fetch, under the box's current policy (`web.PAGE_SCRIPTS` unchanged in spirit).
- Try: Each view's first screen is in the HTML; with scripts off, it and every link work.
- Try: At most about 500 tiles are in the page; 5,000 scroll smoothly; selection, drag, merge and naming work across the whole list.
- Try: `index.html` stays under 300 KB on a synthetic box with 5,000 identities and 20,000 mail conversations.
- Try: A missing piece is named on the page; the rest works.
- Try: Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261201-06-the-identity-page — The identity page

- Try: Left bar: name, kind and category; **Years**: a toggle per year with the year above a smaller count, and All; **Sources**: the same toggle and highlight, with counts, and All; **How they are linked** (counts by role); **In common** (identities and groups most shared); **Reset filters**.
- Try: One calendar above the entries: a week-by-week row per chosen year, or every year; a week goes to its entries.
- Try: Active filters, years and sources, as removable chips beside Reset. Years and sources combine; the address keeps the choice.
- Try: Once any filter is set, a content search field narrows the entries further. Served, it searches inside the texts of messages, mail and documents (ticket 12's `search.text`, limited to this identity's items and the chosen years and sources); from disk it shows disabled, saying it needs Caixa.
- Try: The calendar uses the four-step ramp `#FFE600` to `#FF8800`, grey for none (D19).
- Try: The documents by or naming the identity are entries by date under the source PDF (Caixa's document entries, generalizing `page_links`).
- Try: Served: rename, merge, names and handles, kind and category, beside the name; from disk, none of these show.
- Try: With scripts off, the entries and every link work.
- Try: Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261201-07-the-pdf-page — The PDF page

- Try: The box's sidebar (the template part from the sidebar ticket), Documents ▸ PDF current.
- Try: One heat map of documents by month across the years, four steps from `#FFE600` to `#FF8800`, grey for none.
- Try: Authors as identity tiles (colour, initials, name, a smaller line), filtered by All, Matched, Unrecognized and Unassigned. No "To review", no "By kind", no stacked or folded year sections.
- Try: A window of five years with a chevron each side: left opens a popup of all earlier years, right all later years; choosing one selects it and moves the window; an All years button.
- Try: **Tags** opens a popup of the known tags with an Or / And switch (Or by default); chosen tags show as removable chips. A tag is content, never an identity waiting to be matched.
- Try: From disk, a filter over titles, authors and tags; served, search inside the text with page snippets, and Ask, as today.
- Try: Author tiles open the author's pages as today; the year and author pages carry the sidebar too.
- Try: Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261201-08-names-to-match-the-view — Names to match, the view

- Try: The mockup's table: Name found (and its items), Where, Best match (and why), Identity: **Match** as the main button and one text field; typing a few letters lists existing identities to merge into, and "Create … as a new identity". The hint "Or type a few letters of a name…" shows once, on the topmost open row; the others stay blank. No Another… button, no New identity button, no Just a tag. A decided row shows the decision and **Undo**.
- Try: Tabs by source, only for sources with names waiting; one count of the names waiting, the same in the sidebar (under Unrecognized), the tabs and Needs you.
- Try: A name that is a word is matched only by name (same name, an alias, a close spelling), never by who shares its documents; with no match it stays waiting. An identity waiting to be matched is never a tag (D19).
- Try: From disk the view and its sidebar entry do not show.
- Try: Unrecognized's own naming (drag and drop, suggestions as you type) is unchanged.
- Try: Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261201-09-find — Find

- Try: From disk: names, aliases, titles and tags, from a find index in pieces by first letter; only the letter typed loads.
- Try: Served: also inside messages, mail and documents (ticket 12's `search.text` and the existing document search), each result saying what it is.
- Try: Results grouped by kind (identities, group texts, documents, tags), each a link; Escape clears.
- Try: With scripts off, the box does not show.
- Try: Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261201-10-read-only-and-both-modes-end-to-end — Read-only and both modes, end to end

- Try: `box.status` says `read_only`; with `caixa serve --read-only` no tool shows on any page.
- Try: Every page opens from `file://` and served with no script error; with scripts off, links and first screens work.
- Try: Playwright checks keep what the gates approved (sizes, colours, what is hidden), added beside today's tests, none of which is changed.
- Try: Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261201-11-documentation-and-the-testing-guide — Documentation and the testing guide

- Try: Written only after the maintainer approved every gate; describes what the screenshots show.
- Try: Collector.md explains how a new source adds its sidebar entry, dashboard card and identity links.
- Try: The completion report's testing guide covers every ticket of the project, Safari included.
- Try: Development.md records the project, including *What went wrong* from the briefing.

### 20261201-12-full-text-search-of-messages — Full-text search of messages

- Try: Migration 9: an FTS5 index over `items.text` (external content, `remove_diacritics`), kept in step with inserts, updates and deletes by triggers, as `documents_fts` is. Existing boxes are indexed when they migrate (one statement, not in batches: 400,000 items took seconds in the measurement below).
- Try: A service method `search.text` (read-only, so it also works under `caixa serve --read-only`): a query, optional identity, years and sources, and a limit; it returns item ids, conversation, date, source and a snippet around the match, best first. Accents and case do not matter; a phrase in quotes and a prefix work.
- Try: A bad or empty query returns no results, never an error.
- Try: Documents' pages and messages are searched together by Find, each result saying which it is; the identity filter uses `item_people`, so a search inside Ana's items finds only her items.
- Try: Nothing the owner has marked private is shown beyond what the box already shows.
- Try: A CLI, `caixa search <text> [--person …] [--year …] [--source …]`, for scripts and tests.
- Try: Speed, measured on a synthetic database of 400,000 items (56 MB of text, 216 MB file), not in the tests (D14): one word 8 ms, two words under 1 ms, a phrase under 1 ms, a word with years and sources 7 ms. A prefix that matches nearly every item (`palav*`, 4,000 terms) took 2 s: a very broad prefix ranks every match.
- Try: The index holds its own copy of the text (an index over `items` itself is not safe: its key is text, so its rowids may change if the database is compacted), so it is about the size of the text again plus its words. *(Not done: a line in `caixa doctor` for its size; say if you want it.)*
- Try: Tests use the synthetic family only (never real personal data); today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261202-01-the-source-named-pdf — The source named PDF

- Try: The All view's source table row, the Dashboard's source card and the chart legend say **PDF** for the PDFs.
- Try: The sidebar group is still "Documents", with PDF under it.
- Try: The name is given by the program using Chattr (the source's `name`), not fixed in Chattr; a source with no name given is still called Documents.
- Try: Nothing else on any page changes.
- Try: Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261202-02-names-match-nothing-is-guessed — Names match, nothing is guessed

- Try: `sync_authors`: an exact name or alias of an identity links the author at once; anything else, including names in the owner's organized file names, waits as a pending found name with its documents. No identity is created, and no kind or category set, automatically (D24).
- Try: What is matched to an identity takes that identity's category and subcategory, for every category (Apple in Business gives Business; a family member's gives Family and its subcategory). If the identity has none, what is matched takes one when the identity is assigned, and follows it if it is moved (D25).
- Try: The PDF page's and every view's grouping of documents by category follows the identity's category.
- Try: `people.kind` is no longer set, shown or offered: no People / Businesses chips on the index, no "Is a person / business" tools (index footer, identity page), no business guessed from a company suffix in Names to match. A Business tile (the Business category or a subcategory) keeps its squarer face; the Dashboard's counts follow the category. The stored kinds stay in the database, ignored.
- Try: The one-time clean-up (D27): returns to pending found names each identity created automatically from a PDF author that is untouched since (no category or subcategory, no messages or mail, never edited or named by hand, no name or alias given by the owner), with its documents; reports how many before changing anything (and as `--dry-run` on the command line); runs once, recorded in the change log; leaves everything the owner sorted or edited.
- Try: Merging and renaming still refile documents as today; undo of the clean-up is not offered, the found names return to Names to match.
- Try: Tests that pin the old author model (`tests/test_identities_authors.py`, `tests/test_documents_view.py`, `tests/test_dashboard.py`, `tests/test_service_people.py`, `web/tests/e2e-categories.test.ts` for the chips, `e2e-names.test.ts`) are changed only with the maintainer's agreement, each listed in Notes first (D18).
- Try: Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261202-03-identities-with-only-documents-and-unmatched — Identities with only documents, and unmatched names, on the index

- Try: A program using Chattr passes it the identities it knows that have no messages (`overview`), and Chattr draws their tiles in All, Unassigned and their category, counted in the sidebar, in the filter, sort and letter rail, with their items by source in the hover (PDF among them).
- Try: Their identity page is the same page (R8), the documents being its entries (dated, under PDF), with the left bar, calendar, chips and tools as for any identity.
- Try: A pending PDF name is a tile in Unrecognized: name, its documents counted, the naming field (type to match an identity or name a new one), drag onto a person to merge, and a page listing its documents; matching it moves its documents to the identity and the identity's category follows.
- Try: Dragging an identity (with or without messages) onto another merges them (`people.merge`), refiling documents as today.
- Try: The sidebar counts, the Dashboard's numbers and the identity tiles agree with each other; every number is what the page it leads to shows.
- Try: The index stays small: these tiles come from the data pieces like the others (R3).
- Try: Tests that pin the old model are changed only with the maintainer's agreement, listed in Notes first (D18).
- Try: Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261202-04-the-pdf-page-as-the-documents-view — The PDF page as the documents view

- Try: No author tiles; the per-year author pages are no longer drawn (the files stay filed by year and author).
- Try: Category buttons (All, Family, Friends, Business, Acquaintances, Unassigned, Unrecognized, each with its count) replace Matched / Unrecognized / Unassigned and count as the sidebar does.
- Try: The documents are rows (date, title, identity with its category dot, tags) in date order, narrowed by category, year (several, as now), tags (Or / And) and the words typed; from data pieces, drawn only near the screen, so 2,000+ documents are light; first screen in the page.
- Try: A row opens the PDF in the overlay (at the page, when it came from a search); its identity name links to the identity's page; an unmatched name links to its page in Unrecognized.
- Try: The heat map, the five-year window with chevrons, Tags, search inside the documents and Ask work as approved.
- Try: With scripts off the first rows and their links work; read-only shows no tool.
- Try: Tests that pin the author tiles and pages (`tests/test_documents_view.py`, `web/tests/e2e-documents.test.ts`) are changed only with the maintainer's agreement, listed in Notes first (D18).
- Try: Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261202-05-names-to-match-match-all-that-have-a-suggestion — Names to match: match all that have a suggestion

- Try: Names to match has **Match all that have a suggestion**; it asks first, saying how many names it will match, and matches only those whose reason is the same name, or the same without a company suffix (never "close to it", or by shared items).
- Try: It acts on the tab chosen (All or one source), keeps one count in the sidebar, tabs, footer and Needs you, and each matched row shows its decision with Undo.
- Try: What is matched takes the identity's category and subcategory (R17).
- Try: Only when served; from disk nothing shows; read-only shows nothing.
- Try: Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

### 20261202-06-documentation-for-round-two — Documentation for round two

- Try: Written only after the maintainer approved every round-two gate; describes what the screenshots show.
- Try: Collector.md says that every source's names are matched the same way, and how a new source passes its identities with no messages and its found names.
- Try: The testing guide covers tickets 17 to 21, the clean-up included, and the full suite run.
- Try: Development.md records round two (what the maintainer saw live, and what changed).

---

## Backlog

- A new frame or subsystem for the pages ("shell"). The existing pages are extended.
- New sources (photos, video, audio, Obsidian). Room is left for them in the code, never on the
  screen.
- Places as an identity kind (they come with photos).
- Moving message handles into Names to match (D9). They keep today's naming in Unrecognized.
- Search across mail and messages, and Ask beyond documents (Stage 2).
- Splitting very large person pages into per-year data. They stay as Chattr draws them; this is
  noted under Risks for later.
- Presentation mode (Stage 3). The read-only flag hides the tools so it can reuse the pages.
- Changing how sources are imported, filed or named on disk.
- A release (after the maintainer's test of the PDF import with identities).


