---
id: 20261224-04-the-index-and-a-bare-gallery
title: The index and a bare gallery
type: feature
priority: high
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-02-made-up-photos-a-small-family-and-a-very-large
- 20261224-03-the-database-and-the-settings
subtasks: []
---
## Description

The gallery's data files, made from the database, and a page that shows a very large library from the
folder, drawing only the photos on the screen. No panels yet.

## Acceptance criteria

- [ ] `index.html` at the root of the Master Folder opens from the folder and shows the photos at their own proportions, newest first, with a slider for their size.
- [ ] Only the photos near the screen are in the page, wherever it is scrolled.
- [ ] A photo's full metadata is not in the index, but in pieces loaded when asked for.
- [ ] Writing the index again after a small change rewrites only the pieces that changed.
- [ ] Nord, light and dark.
- [ ] The page asks for nothing outside the folder.

## Context

D2, D6, D16, D21, R4.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: The gallery's data files
Files: `src/qfoto/words.py` (text as it is searched), `src/qfoto/index.py` (pieces of 5,000 photos in columns, full metadata in pieces of 100, only those that changed; `index.html`), `src/qfoto/gallery/index.html`, `tests/test_index.py`, `tests/photos/words.json` (the same cases for Python and the page).
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [ ] done

### T02: The store and the layout
Files: `src/qfoto/gallery/core.js` (loading, helpers), `store.js` (the pieces joined, in order of date), `layout.js` (rows of photos at their own proportions), `tests/gallery/load.mjs`, `store.test.mjs`, `layout.test.mjs`.
Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs'`
- [ ] done

### T03: The page that draws only what is on the screen
Files: `src/qfoto/gallery/grid.js`, `gallery.js`, `gallery.css`, `tests/browser/open.mjs`, `tests/browser/grid.test.mjs`, `tests/big_library.py` (writes the index too).
Verify: `node --test 'tools/qfoto/tests/browser/*.test.mjs'`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
