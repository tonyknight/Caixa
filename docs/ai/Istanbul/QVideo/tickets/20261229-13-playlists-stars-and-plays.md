---
id: 20261229-13-playlists-stars-and-plays
title: Playlists, stars and plays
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

JSPF files in `Playlists/`, made in the page or by hand, and what you did with a video.

## Acceptance criteria

- [x] A playlist written by hand is found, and what is not in the vault is named, not dropped.
- [x] Videos are dragged onto a playlist on the left.
- [x] A playlist made from the folder can be saved as a file.

## Context

Requirements: R12.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

As in qaudio, without albums. Taking a playlist's changes from the page (put, remove) comes with the service in ticket 18.

### T01: The files

Files: `tools/qvideo/src/qvideo/playlists.py`, `scan.py`, `importer.py`, `rebuild.py`, `telling.py`, `index.py`, `tests/test_playlists.py`

JSPF in `Playlists/`, by hand or made: an entry is found by its fingerprint, its place, its title and artist, or the name of its file; what is not here is kept and named. Found ones get their fingerprint written into the file. The page has them in `playlists.js`.

Verify: `python -m pytest -q tests/test_playlists.py tests/test_index.py tests/test_scan.py`

- [x] done

### T02: Playlists in the page

Files: `page/lists.js`, `asking.js`, `lines.js`, `reading.js`, `views.js`, `page.js`, `coming.js`, `suggest.js`, `tests/page/lists.test.mjs`, `tests/browser/lists.test.mjs`

On the left with how many are on each, as tiles, and each as a page of lines that are put in order by hand or with the keys. Made from videos, the queue or a search; saved as a file from the folder.

Verify: `node --test tests/page/lists.test.mjs tests/browser/lists.test.mjs`

- [x] done

### T03: Dragged onto them

Files: `page/carry.js`, `grid.js`, `page.css`, `tests/browser/carry.test.mjs`

A still or a line is taken with the mouse and let go on a playlist on the left, or where a new one is made.

Verify: `node --test tests/browser/carry.test.mjs`

- [x] done

### T04: Plays and stars

Files: `page/page.js`, `stars.js`, `store.js`, `keys.js`, `details.js`, `tests/browser/stars.test.mjs`, `tests/page/store.test.mjs`

What was watched to its half, or for four minutes, was played. Stars are shown, and given where the service keeps them: beneath the video, in the menu, with the keys 0 to 5.

Verify: `node --test tests/browser/stars.test.mjs tests/page/store.test.mjs`

- [x] done

## Completion report

- **Outcome:** Playlists are JSPF files in Playlists/. An entry is found by its fingerprint, its place, or by what it is called, also by the name of a home video file; what is found gets its fingerprint written into the file, and what is not in the vault is named on the page. They are made, ordered by hand, filled by dragging videos onto them on the left, and saved as a file; a search can be saved as one that keeps itself up to date. What was watched to its half counts as watched. Stars are shown everywhere, and given once a service keeps them (ticket 18).
- **Files:** src/qvideo/playlists.py, scan.py, importer.py, rebuild.py, telling.py, index.py, pages.py; page/lists.js, lines.js, carry.js, asking.js, stars.js, views.js, page.js, coming.js, grid.js, store.js, keys.js, reading.js, page.css; tests/test_playlists.py, tests/page/lists.test.mjs, tests/browser/lists, carry, stars; the Rules, sections 13 and 14
- **Errors:** On a phone hidden buttons left the names in a playlist no room; they take none now.
- **Verify:** test_playlists 33 passed; importer, rebuild, scan and undo 41 passed; page tests 58 passed; browser tests lists, carry, stars 14 passed, side, page, search, dashboard, player, queue, keys, artist 36 passed; mypy clean; looked at by day, by night and on a phone.

## Review

Clean. Lines of the queue and of a playlist are drawn by one function, and share their keys. Writing playlists, plays and stars into the vault comes with the service in ticket 18.

## Notes

Append-only running log. Each entry dated.
