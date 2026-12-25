---
id: 20261225-04-the-index-and-a-bare-player
title: The index and a bare player
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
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

- [ ] Opened from the folder, the page shows artists, an artist's albums and songs, and plays them.
- [ ] Only what is on the screen is drawn.
- [ ] The next song starts without a gap that can be heard, and browsing does not stop the sound.
- [ ] Only data files that changed are written again.
- [ ] Without scripts the page says what the folder is.

## Context

Requirements: D30 to D33, D34; R10 in part.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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

- [ ] done

### T03: The player

Files: `page/player.js`, `page/queue.js`, `tests/page/queue.test.mjs`, `tests/browser/open.mjs`, `tests/browser/player.test.mjs`

Two players that take turns, the next one started a hair before the end. The queue is a list and a place in it.

Verify: as T02, and `node --test 'tools/qaudio/tests/browser/*.test.mjs'`

- [ ] done

### T04: The page

Files: `page/page.js`, `rows.js`, `list.js`, `tiles.js`, `bar.js`, `views.js`, `page.css`, `tests/browser/page.test.mjs`

Artists, an artist's albums and songs, an album, all songs; the bar below. Only what is on the screen is drawn. In Nord, light and dark.

Verify: as T03; screenshots looked at

- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
