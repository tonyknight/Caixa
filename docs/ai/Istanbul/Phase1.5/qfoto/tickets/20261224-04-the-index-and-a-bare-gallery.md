---
id: 20261224-04-the-index-and-a-bare-gallery
title: The index and a bare gallery
type: feature
priority: high
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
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

- [x] `index.html` at the root of the Master Folder opens from the folder and shows the photos at their own proportions, newest first, with a slider for their size.
- [x] Only the photos near the screen are in the page, wherever it is scrolled.
- [x] A photo's full metadata is not in the index, but in pieces loaded when asked for.
- [x] Writing the index again after a small change rewrites only the pieces that changed.
- [x] Nord, light and dark.
- [x] The page asks for nothing outside the folder.

## Context

D2, D6, D16, D21, R4.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The gallery's data files
Files: `src/qfoto/words.py` (text as it is searched), `src/qfoto/index.py` (pieces of 5,000 photos in columns, full metadata in pieces of 100, only those that changed; `index.html`), `src/qfoto/gallery/index.html`, `tests/test_index.py`, `tests/photos/words.json` (the same cases for Python and the page).
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: The store and the layout
Files: `src/qfoto/gallery/core.js` (loading, helpers), `store.js` (the pieces joined, in order of date), `layout.js` (rows of photos at their own proportions), `tests/gallery/load.mjs`, `store.test.mjs`, `layout.test.mjs`.
Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs'`
- [x] done

### T03: The page that draws only what is on the screen
Files: `src/qfoto/gallery/grid.js`, `gallery.js`, `gallery.css`, `tests/browser/open.mjs`, `tests/browser/grid.test.mjs`, `tests/big_library.py` (writes the index too).
Verify: `node --test 'tools/qfoto/tests/browser/*.test.mjs'`
- [x] done

## Completion report

- **Outcome:** `qfoto.index.write` makes the gallery's files: the photos in pieces of 5,000 (22.6 MB in all for 200,000 photos), full metadata in pieces of 100, and `index.html` at the root, which explains the folder when scripts are off. Writing 200,000 photos takes 7 s, and 0.1 s when one changed; a file that would be the same is not written. The page opens from the folder, shows the photos at their own proportions, newest or oldest first, with a slider for size, and keeps about 100 photos in the page wherever it is scrolled. Nord, light and dark.
- **Files:** `src/qfoto/words.py`, `index.py`, `thumbnails.py` (the two sizes only), `src/qfoto/gallery/` (`index.html`, `core.js`, `store.js`, `layout.js`, `grid.js`, `gallery.js`, `gallery.css`); `tests/test_index.py`, `tests/photos/words.json`, `tests/gallery/`, `tests/browser/`, `tests/big_library.py`.
- **Errors:** browsers stop short of a page tall enough for 200,000 large photos, so beyond 8 million pixels the page is shorter than its photos and the grid keeps the difference (tested at 33 million). Photos on their way showed the browser's broken-picture frame; now they appear only when they are there. Lines were always lower than the size asked for; they now go to whichever side is nearer.
- **Verify:** `python -m pytest -q tests`: 76 passed; `python -m mypy`: no issues; `node --test` for `tests/gallery` and `tests/browser`: 13 passed; screenshots in light and dark looked at.

## Review

2026-12-24, in session. **Verdict: clean, two minors.**

- *Minor:* a Master Folder that already has an `index.html` of its own keeps it, and the gallery is then `qfoto.html`. The Requirements did not foresee this case; no page of the owner's is ever overwritten.
- *Minor:* keywords that only repeat a level of a photo's nested tags are shown once, as many programs write both.

## Notes

Append-only running log. Each entry dated.
