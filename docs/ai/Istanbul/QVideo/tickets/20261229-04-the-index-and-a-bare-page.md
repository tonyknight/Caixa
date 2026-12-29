---
id: 20261229-04-the-index-and-a-bare-page
title: The index and a bare page
type: feature
priority: high
status: done
created: 2026-12-29
updated: 2026-12-29
closed: 2026-12-29
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

The page's data, and a first page that shows artists, days and a list, and plays, from the folder.

## Acceptance criteria

- [x] `index.html` opens from the folder with nothing running and shows the videos of either purpose.
- [x] Browsing changes what is shown and the address, never the page.
- [x] A click plays a video, and the next one follows.

## Context

Requirements: D2, D28; R3.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

The form of the page's data and its frame are qaudio's; what is in them is new, as videos have no albums, and home videos have days and tags. The player is one element that stays in the page: large where a video is looked at, small in the corner everywhere else.

### T01: The page's data

Files: `src/qvideo/index.py`, `pages.py`, `page/index.html`, `tests/large_vault.py`, `tests/test_index.py`

Everyone, the tags, the videos in pieces of 5,000 in columns, what the owner did with them, and the rest in small pieces; only what changed is written. A very large vault straight from `large_library.py`.

Verify: `python -m pytest -q tests/test_index.py`

- [x] done

### T02: What the page knows

Files: `page/core.js`, `address.js`, `store.js`, `tests/page/`

The pieces joined, the order of all (artist, year, title; or day and time), the days, and what belongs to an artist, a tag, a year.

Verify: `node --test 'tests/page/*.test.mjs'`

- [x] done

### T03: A bare page

Files: `page/rows.js`, `tiles.js`, `grid.js`, `queue.js`, `player.js`, `screen.js`, `views.js`, `reading.js`, `page.js`, `page.css`, `tests/browser/page.test.mjs`

Artists, years and days, every video as a still; a click plays it, the next one follows, and it goes on in the corner while one looks further.

Verify: `node --test 'tests/browser/*.test.mjs'`

- [x] done

## Completion report

- **Outcome:** The index and a first page, for either purpose, from the folder: artists, years and days, every video as a still beneath headings, one video large with what goes with it. A click plays, the next one follows, and what plays goes on in the corner while one looks further.
- **Files:** `tools/qvideo/src/qvideo/index.py`, `pages.py`, `page/`, `tests/large_vault.py`, `tests/test_index.py`, `tests/page/`, `tests/browser/`
- **Errors:** none
- **Verify:** 78 Python tests, 25 of the page with and without a browser; `mypy` no issues; looked at in light and dark

## Review

2026-12-29, in session. **Verdict: clean.** Large and small are one element that never moves in the page, as a video that is moved stops. Search, lists, the panel on the left and the full player come with tickets 5 and 11 to 13.

## Notes

Append-only running log. Each entry dated.
