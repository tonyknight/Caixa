---
id: 20261229-12-the-artist-s-page-and-the-player
title: The artist's page and the player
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

An artist's videos by year, and the whole player: queue, keys, full screen, the small window, and what cannot be played.

## Acceptance criteria

- [x] An artist's page shows their videos by year and those they are a guest on, and plays them in that order.
- [x] Browsing goes on while the video plays in a small window.
- [x] A video that this browser cannot play says so in one sentence, and is passed over in a queue.
- [x] A long video goes on where it was left.

## Context

Requirements: D14, D28; R11.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

The queue, the menu, the keys and the window with everything that is known are those of qaudio, spoken of videos. The page keeps the place of long videos in this browser for now; the service does it from ticket 18 on. Texts and pictures of artists are ticket 14; stars and playlists ticket 13.

### T01: The place in a long video

Files: `src/qvideo/page/{store,page}.js`, `tests/page/store.test.mjs`

Longer than ten minutes: it goes on there, also at the next visit; near its end it is over.

Verify: `node --test tests/page/*.test.mjs`

- [x] done

### T02: The screen

Files: `src/qvideo/page/screen.js`, `page.css`, `tests/browser/player.test.mjs`

Small pictures along the line, volume, speed, full screen, small window, shuffle, repeat; the buttons go when nothing moves; one sentence for what cannot be played.

Verify: `node --test tests/browser/player.test.mjs`

- [x] done

### T03: Queue, menu, keys

Files: `src/qvideo/page/{coming,menu,keys,page,grid}.js`, `tests/browser/{queue,keys}.test.mjs`

As in qaudio, and F.

Verify: `node --test tests/browser/{queue,keys}.test.mjs`

- [x] done

### T04: An artist, a video

Files: `src/qvideo/page/{views,details}.js`, `tests/browser/artist.test.mjs`

Their videos by year, those as a guest, all of it played in that order; what is known of a video, with its links.

Verify: `node --test tests/browser/artist.test.mjs`

- [x] done

## Completion report

- **Outcome:** An artist has a page with their videos by year and those as a guest, all played in that order. The player has small pictures along its line, volume, speed, shuffle, repeat, full screen, a small window that stays while one browses, a queue that can be reordered and is there the next time, a menu on every still, the keys of qaudio and F, and the media keys. A video longer than ten minutes goes on where it was left. A window tells everything that is known of a video.
- **Files:** tools/qvideo/src/qvideo/page/{menu,keys,coming,details}.js new; screen, page, grid, views, store, page.css, pages.py; tests/browser/{player,queue,keys,artist}.test.mjs, tests/page/store.test.mjs
- **Errors:** A class of the slider had the name of the rows of the grid and pushed them apart: renamed. On a telephone the picture was wider than the page and the queue too narrow: fixed. qaudio has the second fault too: recorded in the backlog, not touched.
- **Verify:** 50 page tests, 36 browser tests pass; looked at by day and night and at the width of a telephone

## Review

The strip along the line, the notes for what cannot be played, and the place of long videos were checked by tests with real films of 700 seconds. The place is kept in this browser until the service (ticket 18) keeps it. Critical 0, Important 0, Minor 0.

## Notes

Append-only running log. Each entry dated.
