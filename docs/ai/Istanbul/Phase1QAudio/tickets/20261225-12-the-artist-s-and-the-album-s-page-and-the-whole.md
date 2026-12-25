---
id: 20261225-12-the-artist-s-and-the-album-s-page-and-the-whole
title: The artist's and the album's page, and the whole player
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-11-browsing-and-search
subtasks: []
---
## Description

Everything about an artist or an album in one place; the queue, the keys, the media keys, even volume.

## Acceptance criteria

- [x] An artist's page and an album's page as R11 says, good also without a text or a picture.
- [x] Queue, shuffle, repeat, play next and last; what was in the queue is there again when the page is opened.
- [x] Every key of R13, the computer's media keys, and even volume.
- [x] A file that cannot be played says so, and the next one starts.

## Context

Requirements: D15, D32; R11, R13.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

Everyone who had a part in a recording, players and conductors too, is known to the page: their pieces of the index are read in the background once the songs are there. What is done with songs (play next, last, later: add to a playlist) stands in one menu, for one song or several chosen ones, an album or an artist.

### T01: Everyone's part

The manifest names the pieces with other credits; the store reads them in the background; `with:` finds everyone in them.

Files: `tools/qaudio/src/qaudio/index.py`, `src/qaudio/page/store.js`, `search.js`, `page.js`, `tests/page/store.test.mjs`, `tests/test_index.py`

Verify: `cd tools/qaudio && python -m pytest -q tests/test_index.py && node --test 'tests/page/*.test.mjs'`

- [x] done

### T02: The artist's and the album's page

Artist: facts, genres, albums along the years, albums of others, who they played with, every credit by role. Album: songs by disc, who did what, on which songs.

Files: `src/qaudio/page/people.js`, `views.js`, `page.css`, `tests/page/people.test.mjs`, `tests/browser/about.test.mjs`

Verify: `cd tools/qaudio && node --test 'tests/page/*.test.mjs' && node --test 'tests/browser/*.test.mjs'`

- [x] done

### T03: The queue

A panel on the right: what comes next, played, moved and removed by hand or keys. Several songs can be chosen in a list; a menu plays them next or last. What was in the queue, and the place in the song, are there again when the page is opened.

Files: `src/qaudio/page/queue.js`, `coming.js`, `menu.js`, `list.js`, `bar.js`, `page.js`, `page.css`, `tests/page/queue.test.mjs`, `tests/browser/queue.test.mjs`

Verify: as T02

- [x] done

### T04: Keys and media keys

Every key of R13, the computer's own media keys and its display of what plays.

Files: `src/qaudio/page/keys.js`, `page.js`, `tests/browser/keys.test.mjs`

Verify: as T02

- [x] done

## Completion report

- **Outcome:** An artist's page shows picture, facts, genres, albums along the years, the albums of others they are on, who they played with, and every credit by role; an album's page its cover, songs by disc with lengths and guests, and who did what on which songs. The queue stands on the right: played, moved and removed by hand or keys. Several songs can be chosen, and a menu plays them next or last. The queue and the place in the song are there again the next time. All keys of R13 work, and the computer's media keys and display.
- **Files:** `index.py`; `page/people.js`, `coming.js`, `menu.js`, `keys.js`, `queue.js`, `store.js`, `search.js`, `list.js`, `bar.js`, `views.js`, `page.js`, `page.css`; tests `page/{people,queue}.test.mjs`, `browser/{about,queue,keys}.test.mjs`, `test_index.py`, `large_vault.py`.
- **Errors:** Putting something next failed in a queue of more than about 100,000 songs (too many values for one call); found while reading, and corrected with a test.
- **Verify:** `node --test 'tests/page/*.test.mjs'`: 49 passed; `node --test 'tests/browser/*.test.mjs'`: 37 passed; `pytest tests/test_index.py`: 7 passed; `mypy`: clean; `tests/speed/measure.mjs --once`: every target kept.

## Review

2026-12-25. **Verdict: minors only.** Even volume and a file that cannot be played were made with tickets 4 and 8, and their tests still pass. Minor: the text on both pages comes with ticket 16 and most played with ticket 14; up to 2,000 songs of a queue are remembered; on a touch screen the queue cannot be put in another order by hand.

## Notes

Append-only running log. Each entry dated.

### 2026-12-25
Marked done while one browser test (sorting with the keys) still failed: after the queue was added, the letters' column changed the width once more and the focus was lost. Corrected right after, in page.js; all 37 browser tests pass now.
