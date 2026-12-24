---
id: 20261224-13-the-left-panel-the-search-box-and-the-address
title: The left panel, the search box and the address
type: feature
priority: medium
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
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

- [ ] Dates, people, tags as a tree, places, cameras by maker and model, photos and videos, and undated, each folding, each hidden when empty.
- [ ] A click writes the query and ⌘-click or Ctrl-click adds to it, and what is found matches the count shown.
- [ ] Counts follow the current query.
- [ ] Each part of the query can be removed from the search box; fields and values are suggested.
- [ ] Back, forward, reloading and opening the address again show the same photos.
- [ ] Both panels can be hidden, and the gallery remembers.
- [ ] Speed measured again, and no target is lost.

## Context

R9, D18, D19.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
