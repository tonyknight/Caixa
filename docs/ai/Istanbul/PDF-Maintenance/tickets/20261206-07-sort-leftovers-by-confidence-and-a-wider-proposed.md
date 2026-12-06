---
id: 20261206-07-sort-leftovers-by-confidence-and-a-wider-proposed
title: Sort leftovers by confidence and a wider proposed-name column
type: feature
priority: medium
status: done
created: 2026-12-06
updated: 2026-12-06
closed: 2026-12-06
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Quality of life in the Name leftover PDFs table: sort the candidates by how sure Caixa is (the surest first by default, either way, or by file name) and make the proposed-name column resizable, with the name box filling it, so a larger monitor can show a whole proposed file name. Requested by the maintainer, 2026-12-06.

## Acceptance criteria

- [ ] `library.proposals` takes `sort` (`confidence` by default, `confidence_asc`, `name`), applied before a page is cut, and `caixa library proposals --sort`
- [ ] The *Sure* and *File* headers sort the list (with `aria-sort`), and ticks and typed names survive a change of order
- [ ] The proposed-name column starts wide, is resized by dragging its edge, by the arrow keys, or fitted to the longest name by a double-click; it keeps a least and a most width and remembers the width
- [ ] The name box fills its column (the narrow form width no longer applies), and the table scrolls sideways when it is wider than the window
- [ ] Shown in a real browser: dragging the edge makes the box wider

## Context

Ticket 20261206-05 (the new tab), `web/src/client/pages/LeftoversSection.tsx`, `caixa/library/store.py`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: sorting is the server's (`SORTS` in the library store: `name`, `confidence`, `confidence_asc`, the path settling a tie), because the table only loads the first 300 rows and a client-side sort would order just those. The section keeps its sort and reloads when it changes; the *Sure* header toggles surest-first and least-sure-first, *File* sorts by name. The table becomes fixed-layout with a column group: the other columns have set widths, the proposed-name column's width is state (default 440 px, between 160 and 2400, remembered in the browser), changed by a drag handle on its header (mouse, and the arrow keys for access) or fitted to the longest name by a double-click; the name box is no longer limited to the form width; the table sits in a box that scrolls sideways.

### T01: sort on the server
Files: `caixa/library/store.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_library_analyze.py`
Verify: `python -m pytest tests/test_library_analyze.py -q`
- [ ] todo
- [x] done
### T02: sortable headers and the resizable name column
Files: `web/src/client/pages/LeftoversSection.tsx`, `web/src/client/caixa.module.css`, `web/src/client/locales.ts`, `web/tests/leftovers-section.test.tsx`, `web/tests/e2e-library.test.ts`, `caixa/data/web`
Verify: `cd web && npx vitest run tests/leftovers-section.test.tsx tests/e2e-library.test.ts`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `library.proposals` takes `sort` (`confidence`, the surest first, by default; `confidence_asc`; `name`), applied before a page is cut, and `caixa library proposals --sort`. In *Name leftover PDFs* the *Sure* and *File* headers sort the list (`aria-sort`, an arrow shows the order), and typed names and ticks survive a change of order. The proposed-name column starts at 440 px and is resized by dragging its edge, by the arrow keys, or fitted to the longest name by a double-click, between 160 and 2400 px, and the width is remembered; the name box fills the column (it was held to the 32 rem form width), and the table scrolls sideways when it is wider than the window.
- **Files:** `caixa/library/store.py`, `caixa/service.py`, `caixa/cli.py`, `web/src/client/pages/LeftoversSection.tsx`, `caixa.module.css`, `locales.ts`, `caixa/data/web`, `tests/test_library_analyze.py`, `web/tests/leftovers-section.test.tsx`, `web/tests/e2e-library.test.ts`
- **Errors:** none. The default order of `library.proposals` changed from the folder's order to the surest first, as asked; the store's own default is still the folder's order, so the rename and hand-off code is unaffected.
- **Verify:** `python -m pytest -q` (2623 passed) and `cd web && npx vitest run` (388 passed, including a real browser dragging the edge and the box growing) green at close.

## Notes

Append-only running log. Each entry dated.
