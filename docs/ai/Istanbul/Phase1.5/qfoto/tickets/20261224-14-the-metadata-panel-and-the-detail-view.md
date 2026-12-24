---
id: 20261224-14-the-metadata-panel-and-the-detail-view
title: The metadata panel and the detail view
type: feature
priority: medium
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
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

- [x] Every value the Schema holds for a photo can be seen, in plain words; values the query knows lead to the photos that share them.
- [x] Where sources disagreed, it says so and shows the others.
- [x] The detail view shows the large thumbnail at once and then the file itself, with its neighbours made ready.
- [x] Every key in R12 works, in the detail view and the gallery; Escape returns to the same place.
- [x] A video plays where the browser can; what cannot be shown has its large thumbnail and a link to the file.
- [x] Speed measured again, and no target is lost.

## Context

R9, R12.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: A photo in plain words, and its panel
Files: `src/qfoto/gallery/about.js`, `info.js`, `tree.js`, `gallery.js`, `grid.js`, `gallery.css`, `src/qfoto/index.py`, `tests/gallery/about.test.mjs`, `tests/browser/info.test.mjs`, `tests/browser/open.mjs`, `tests/test_index.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`; `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`
- [x] done

### T02: The detail view, and the keys
Files: `src/qfoto/gallery/detail.js`, `gallery.js`, `grid.js`, `gallery.css`, `tests/browser/detail.test.mjs`.
Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`
- [x] done

### T03: Speed measured again, the next photo with it
Files: `tests/speed/measure.mjs`.
Verify: `node tests/speed/measure.mjs <the large library>`
- [x] done

## Completion report

- **Outcome:** the panel on the right says in plain words everything the database holds about the chosen photo, with links to the photos that share a value and a note where sources disagreed; the detail view shows a photo at full size, with every key of R12.
- **Files:** `src/qfoto/gallery/about.js`, `info.js`, `detail.js`, `gallery.js`, `grid.js`, `tree.js`, `core.js`, `gallery.css`, `src/qfoto/index.py` (its form is now version 4); `tests/gallery/about.test.mjs`, `tests/browser/info.test.mjs`, `detail.test.mjs`, `open.mjs`, `tests/speed/measure.mjs`.
- **Errors:** the frame around a chosen photo took the second of two clicks, so that a double click did nothing; found by the browser tests, and every click is now the photo's own.
- **Verify:** `python -m pytest -q tests`: 422 passed; `python -m mypy`: no issues; `node --test` (gallery and browser): 55 passed. Screenshots light and dark looked at, with a photo and with a video. Speed in milliseconds, fast and slowed six times: first photos 320 and 1277 (targets 1000, 3000), scrolling 17 and 50 (50, 150), a jump 133 and 195 (300, 900), a change of the query 26 and 150 (100, 300), the next photo 10 and 53 (100, 300).

## Review

2026-12-24, in session. **Verdict: clean, two minors.**

- *Minor:* a click chooses a photo and two open it, as on a Mac; on glass one opens it. The Requirements do not say; asked of the maintainer.
- *Minor:* T01's commit already holds `detail.js`, because the page needs both; T02's holds its tests.

## Notes

Append-only running log. Each entry dated.
