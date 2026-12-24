---
id: 20261224-13-the-left-panel-the-search-box-and-the-address
title: The left panel, the search box and the address
type: feature
priority: medium
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
notes: ''
parent:
depends_on:
- 20261224-12-the-query
subtasks: []
---
## Description

The ways to narrow down, each writing the query; the search box that shows it; and an address that
holds it.

## Acceptance criteria

- [x] Dates, people, tags as a tree, places, cameras by maker and model, photos and videos, and undated, each folding, each hidden when empty.
- [x] A click writes the query and ⌘-click or Ctrl-click adds to it, and what is found matches the count shown.
- [x] Counts follow the current query.
- [x] Each part of the query can be removed from the search box; fields and values are suggested.
- [x] Back, forward, reloading and opening the address again show the same photos.
- [x] Both panels can be hidden, and the gallery remembers.
- [x] Speed measured again, and no target is lost.

## Context

R9, D18, D19.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The address, and the search box
Files: `src/qfoto/gallery/address.js`, `box.js`, `gallery.js`, `gallery.css`, `index.html`, `src/qfoto/index.py`, `tests/browser/search.test.mjs`.
Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`
- [x] done

### T02: The left panel
Files: `src/qfoto/gallery/panel.js`, `tree.js`, `gallery.js`, `gallery.css`, `tests/browser/panel.test.mjs`, `tests/gallery/suggest.test.mjs`.
Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`
- [x] done

### T03: Speed measured again, a change to the query with it
Files: `tests/speed/measure.mjs`.
Verify: `node tests/speed/measure.mjs <the large library>`
- [x] done

## Completion report

- **Outcome:** the left panel narrows the gallery by dates, people, tags, places, cameras and kind, with counts that follow the query; the search box holds the query as parts that can be removed or changed, and suggests; everything shown is in the address.
- **Files:** `src/qfoto/gallery/address.js`, `box.js`, `panel.js`, `gallery.js`, `gallery.css`, `grid.js`, `layout.js`, `search.js`, `store.js`, `src/qfoto/index.py` (its form is now version 3); `tests/browser/search.test.mjs`, `panel.test.mjs`, `tests/speed/measure.mjs`, `query.mjs`.
- **Errors:** three things made the slowed computer miss its target, and were changed: photos were put in order by comparing them one by one, captions were joined in the browser, and what is above and below the screen was drawn at once.
- **Verify:** `node --test` (gallery and browser): 39 passed; `python -m pytest -q tests/test_index.py`: 21 passed; `python -m mypy`: no issues. Screenshots light, dark, and at 390, 700 and 1280 pixels looked at. Speed at 200,000 photos in milliseconds, fast and slowed six times: first photos 366 and 1536 (targets 1000, 3000; 435 and 1946 at the speed trial), scrolling 17 and 83 (50, 150), a jump 134 and 259 (300, 900), a change of the query 30 and 271 (100, 300).

## Review

2026-12-24, in session. **Verdict: clean, three minors.**

- *Minor:* on the slowed computer the first word typed, right after opening, takes about 0.6 s; the target is measured on the middle of seven queries.
- *Minor:* T01's commit already holds `panel.js`, because the page needs both; T02's holds its tests.
- *Minor:* undated photos are an entry at the end of Dates, not a section of their own.

## Notes

Append-only running log. Each entry dated.
