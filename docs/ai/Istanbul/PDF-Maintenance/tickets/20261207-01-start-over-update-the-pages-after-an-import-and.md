---
id: 20261207-01-start-over-update-the-pages-after-an-import-and
title: Start over, update the pages after an import, and shift-select a range
type: feature
priority: medium
status: done
created: 2026-12-07
updated: 2026-12-07
closed: 2026-12-07
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Three fixes found by the maintainer after using Name leftover PDFs on a real library, 2026-12-07: the section kept the pass after the import (there was no way to release it and run it again later); after importing, the box's index and PDF page linked to people whose pages were not drawn (a blank window when opened) and the window never offered **Update the pages**; and files could only be ticked one at a time.

## Acceptance criteria

- [ ] **Start over** (`library.forget`, `caixa library forget`) drops the pass's proposals and decisions for the folder and clears the section's ticks, typed names, results and progress; files, the scan, renames and the box are not touched, and a later look starts fresh
- [ ] After a hand-off or an organized import in the window, a change waits for the pages and `pages.pending` is announced when the box has people pages; the section shows **Update the pages**, which draws them, and the links to the new people then resolve
- [ ] A box with no people pages is offered nothing; a finished hand-off has the box read again like an import
- [ ] Shift-click ticks or unticks the run from the file clicked before to this one, skipping names the import would not take; a Shift-click with no start ticks one; the start is forgotten when the list changes
- [ ] Shown in a real browser

## Context

Tickets 20261206-04, -05 and -07; `Service._library_handoff`, `Service._offer_pages`, `web/src/client/pages/LeftoversSection.tsx`; reproduced with a box of messages and people: after a hand-off `index.html` and `Documents/PDF/PDF.html` linked to `People/<new author>/` pages that did not exist until the pages were updated.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: an organized import (the hand-off and `library.import`) now ends by waiting one change for the pages, as any change to people does, and announcing `pages.pending`, when the window is in charge (`batch_pages`), the box has people pages and something was imported (`Service._offer_pages`); its result carries `pending`. The section shows **Update the pages** when that is waiting, and runs `people.update` with progress in the tab. A finished hand-off has the box read again by the store, as an import does. `library.forget(folder)` drops the folder's proposals (the files, the scan and the renames stay); **Start over** calls it and resets every piece of the section's own state. A Shift-click on a tick box ticks or unticks the run between the file clicked before and this one in the list as shown, leaving out names the import would not take; the start is forgotten when the group or the order changes.

### T01: pages after an import, and forgetting a pass
Files: `caixa/service.py`, `caixa/library/store.py`, `caixa/cli.py`, `tests/test_library_pages.py` (new), `tests/test_worker_protocol.py`, `tests/test_library_import.py`
Verify: `python -m pytest tests/test_library_pages.py tests/test_worker_protocol.py tests/test_library_import.py -q`
- [ ] todo
- [x] done
### T02: the section: Start over, Update the pages, Shift-click
Files: `web/src/client/pages/LeftoversSection.tsx`, `web/src/client/store.ts`, `web/src/client/locales.ts`, `web/tests/leftovers-section.test.tsx`, `web/tests/job-progress.test.tsx`, `web/tests/e2e-library.test.ts`, `caixa/data/web`, `docs/Documentation/Collector.md`
Verify: `cd web && npx vitest run tests/leftovers-section.test.tsx tests/job-progress.test.tsx tests/e2e-library.test.ts`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** (1) **Start over**: `library.forget` (and `caixa library forget`) drops a folder's proposals and the decisions on them, leaving the files, the scan, the renames and the box alone; the section's button clears its ticks, typed names, results, progress and the what-is-left card, so a pass can be changed and run again later. (2) **Pages after an import**: reproduced with a box of messages and people: after a hand-off, `index.html` and the PDF page linked to `People/<author>/` pages that did not exist until the pages were updated (a blank window when opened), and the window was never told. An organized import in the window (the hand-off and `library.import`) now waits one change for the pages and announces `pages.pending` when the box has people pages and something was imported; its result carries `pending`; step 4 shows **Update the pages** (`people.update`, with progress in the tab) and the links then resolve; a finished hand-off has the box read again like an import; a box with no people pages is offered nothing. (3) **Shift-click** ticks or unticks the run between the file clicked before and this one, skipping names the import would not take; with no earlier click it ticks one; the start is forgotten when the group or order changes; a line says so.
- **Files:** `caixa/service.py` (`_offer_pages`, `library.forget`), `caixa/library/store.py`, `caixa/cli.py`, `web/src/client/pages/LeftoversSection.tsx`, `web/src/client/store.ts`, `web/src/client/locales.ts`, `caixa/data/web`, `tests/test_library_pages.py` (new), `tests/test_worker_protocol.py`, `tests/test_library_import.py` (the R14 guard lists `library.forget`), `web/tests/leftovers-section.test.tsx`, `job-progress.test.tsx`, `e2e-library.test.ts`, `docs/Documentation/Collector.md`
- **Errors:** I could not see the maintainer's box, so the black window is explained by what I could reproduce (links to people pages that were not drawn), not by the window itself; if a document still will not open after **Update the pages**, that is something else and needs the file's path. The same missing-page links exist after any PDF import that finds a new author (the earlier project's), and are covered here only for organized imports from this tab; the tile of a person whose page is missing still opens a blank page until the pages are updated.
- **Verify:** `python -m pytest -q` (2630 passed) and `cd web && npx vitest run` (396 passed, including a real browser doing Shift-click and Start over) green at close.

## Notes

Append-only running log. Each entry dated.
