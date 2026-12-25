---
id: 20261225-04-the-index-and-a-bare-player
title: The index and a bare player
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-02-made-up-sounds-a-small-family-and-a-very-large
- 20261225-03-purposes-the-database-and-settings
subtasks: []
---
## Description

The page's data files, and a page over them that lists artists, albums and songs and plays them, from the folder.

## Acceptance criteria

- [x] Opened from the folder, the page shows artists, an artist's albums and songs, and plays them.
- [x] Only what is on the screen is drawn.
- [x] The next song starts without a gap that can be heard, and browsing does not stop the sound.
- [x] Only data files that changed are written again.
- [x] Without scripts the page says what the folder is.

## Context

Requirements: D30 to D33, D34; R10 in part.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

The page's data first, then what reads them, then what one sees and hears.

### T01: The page's data files

Files: `tools/qaudio/src/qaudio/index.py`, `page/index.html`, `data/README.txt`, `tests/test_index.py`

Names, albums and songs in script files; songs in pieces of 5,000 and everything about them in pieces of 100. Only what changed is written.

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: The store

Files: `page/core.js`, `page/store.js`, `page/address.js`, `tests/page/load.mjs`, `tests/page/store.test.mjs`, `tests/page/address.test.mjs`

What the page knows, in columns; and its address.

Verify: `node --test 'tools/qaudio/tests/page/*.test.mjs'`

- [x] done

### T03: The player

Files: `page/player.js`, `page/queue.js`, `tests/page/queue.test.mjs`, `tests/browser/open.mjs`, `tests/browser/player.test.mjs`

Two players that take turns, the next one started a hair before the end. The queue is a list and a place in it.

Verify: as T02, and `node --test 'tools/qaudio/tests/browser/*.test.mjs'`

- [x] done

### T04: The page

Files: `page/page.js`, `rows.js`, `list.js`, `tiles.js`, `bar.js`, `views.js`, `page.css`, `tests/browser/page.test.mjs`

Artists, an artist's albums and songs, an album, all songs; the bar below. Only what is on the screen is drawn. In Nord, light and dark.

Verify: as T03; screenshots looked at

- [x] done

## Completion report

- **Outcome:** a vault's page opens from its folder and shows artists, an artist's albums and songs, albums and all songs, and plays them. The next song begins a hair before the last one ends, and browsing does not stop the sound. Only the lines and pictures near the screen are in the page. A change rewrites only the data files it touches; at 100,000 recordings all are made in 2.7 s, and one change is written in 0.3 s. `#recording=<fingerprint>` leads to a recording where it belongs. A short note, `README.txt`, says what the folder is.
- **Files:** `src/qaudio/index.py`, `src/qaudio/data/README.txt`, `src/qaudio/page/` (13 files), `tests/test_index.py`, `tests/page/` (4), `tests/browser/` (3), `tests/large_vault.py`.
- **Errors:** the player that had just finished was made ready for the song after next before its last 12 ms had been heard. The test for the gap found it; it now waits.
- **Verify:** `pytest tests` 65 passed; `mypy` clean; `node --test tests/page` 17 passed; `node --test tests/browser` 12 passed; screenshots looked at, light, dark and at a telephone's width.

## Review

2026-12-25. **Verdict: minors only.**

- Checked against D30 to D34 and R10 (in part). Where a browser's idea of a song's length differs from qaudio's, the next song waits for the real end: a gap of some milliseconds rather than a song cut short.
- Minor: tried in Chromium only; Firefox and Safari are not in this container. Ticket 21 has the list for trying them by hand.
- Minor: an artist without a picture shows the cover of one of their albums until ticket 16 brings pictures.

## Notes

Append-only running log. Each entry dated.
