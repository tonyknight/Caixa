---
id: 20261224-14-the-metadata-panel-and-the-detail-view
title: The metadata panel and the detail view
type: feature
priority: medium
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-13-the-left-panel-the-search-box-and-the-address
subtasks: []
---
## Description

The right panel, which shows all a photo says about itself, and the full-resolution view with its
keys.

## Acceptance criteria

- [ ] Every value the Schema holds for a photo can be seen, in plain words; values the query knows lead to the photos that share them.
- [ ] Where sources disagreed, it says so and shows the others.
- [ ] The detail view shows the large thumbnail at once and then the file itself, with its neighbours made ready.
- [ ] Every key in R12 works, in the detail view and the gallery; Escape returns to the same place.
- [ ] A video plays where the browser can; what cannot be shown has its large thumbnail and a link to the file.
- [ ] Speed measured again, and no target is lost.

## Context

R9, R12.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: A photo in plain words, and its panel
Files: `src/qfoto/gallery/about.js`, `info.js`, `tree.js`, `gallery.js`, `grid.js`, `gallery.css`, `src/qfoto/index.py`, `tests/gallery/about.test.mjs`, `tests/browser/info.test.mjs`, `tests/browser/open.mjs`, `tests/test_index.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`; `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`
- [x] done

### T02: The detail view, and the keys
Files: `src/qfoto/gallery/detail.js`, `gallery.js`, `grid.js`, `gallery.css`, `tests/browser/detail.test.mjs`.
Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`
- [ ] done

### T03: Speed measured again, the next photo with it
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
