---
id: 20261225-17-shows-and-episodes
title: Shows and episodes
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-12-the-artist-s-and-the-album-s-page-and-the-whole
subtasks: []
---
## Description

The second purpose: the show in the centre, episodes by date, and playing for listening to speech.

## Acceptance criteria

- [x] Episodes are filed and dated by D17.
- [x] A show's page has its years, its episodes by date and its cast.
- [x] Each episode goes on where it was stopped, after the browser was closed too.
- [x] Speed, back and forward, the mark for what was heard, and the next episode after it.

## Context

Requirements: D8, D17; R11, R13.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

Filing and dating by D17 are there since tickets 5 to 8 (`filing`, `dates`, `purposes/spoken.yaml`). New: ways of naming episodes that collections use, and the
picture beside a show's episodes. What was heard, and how far, is kept by the recording's fingerprint in the browser (`speech.js`), and comes from
`listening.json` when the service has written it there (ticket 19). The player goes on from there; its bar has 15 seconds back, 30 forward and the speed in
place of shuffle and repeat. After the last of the queue comes the show's next episode. The show's page, years, stations and the first page are for episodes.
The pieces `details/` and `lyrics/`, written since ticket 11, get their place on the page: everything about one recording, and `lyrics:` in the search.

### T01: Names of episodes, and a show's picture
- Files: `src/qaudio/dates.py`, `importer.py`, `page/store.js`; Rules sections 5 and 10; `tests/test_dates.py`, `tests/test_importer.py`
- Verify: `pytest tests/test_dates.py tests/test_importer.py tests/test_family.py tests/test_filing.py`
- [x] done

### T02: Playing speech: going on, speed, back and forward, heard, the next one
- Files: `page/speech.js`, `page.js`, `player.js`, `bar.js`, `keys.js`, `list.js`, `sort.js`, `index.py`; `tests/large_vault.py`; `tests/page/speech.test.mjs`, `tests/browser/speech.test.mjs`
- Verify: `node --test 'tests/page/*.test.mjs'`, `node --test tests/browser/speech.test.mjs tests/browser/player.test.mjs`, `pytest tests/test_index.py`
- [x] done

### T03: The show's page, years, stations and the first page
- Files: `page/views.js`, `values.js`, `page.css`; `tests/browser/shows.test.mjs`
- Verify: `node --test tests/browser/shows.test.mjs`
- [x] done

### T04: Everything about one recording, and `lyrics:`
- Files: `page/details.js`, `page/search.js`, `page/page.js`, `page.css`; `tests/browser/details.test.mjs`, `tests/page/search.test.mjs`
- Verify: `node --test tests/browser/details.test.mjs`, `node --test 'tests/page/*.test.mjs'`
- [x] done

## Completion report

- **Outcome:** A vault of shows is complete in the page. A show has its picture and text, who was on it, its episodes by date with a heading for each year, and *Go on* or *From the first*. Years on the air and stations have pages of their own; the first page begins with what was begun. Each episode goes on where it was left, also after the browser was closed; 15 seconds back and 30 forward, 0.75 to 2 times the speed, a mark for what was heard, and the show's next episode at the end of the queue. The import reads the usual ways collections name episodes (`42-06-17 (012) Title`, `42-06-xx`, `ep012`), takes a show from the file's name when no tag says it, and brings the picture beside a show's episodes, or an artist's. For every kind of vault: a window with everything about one recording, and `lyrics:` in the search.
- **Files:** `src/qaudio/episodes.py`, `dates.py`, `tags.py`, `importer.py`, `source.py`, `listening.py`, `index.py`, `data/schema/1.sql` (`place_at`); `page/speech.js`, `details.js`, `views.js`, `values.js`, `store.js`, `page.js`, `player.js`, `bar.js`, `keys.js`, `list.js`, `menu.js`, `tiles.js`, `page.css`; Rules sections 5, 10 and 13, the Schema.
- **Errors:** The queue was lost when the page was closed within 0.3 seconds of a change; it is written then. Letters in place of a picture were tiny; tiles were no links to a screen reader. Both are right now.
- **Verify:** pytest of episodes, dates, importer, index, describe, covers, documents: 109 passed; schema, cli: passed; mypy clean. Page tests 67 passed; browser tests, 13 files: all passed. Light, dark and narrow pages looked at.

## Review

2026-12-25. **Verdict: minors only.** Read against D17, R10, R11, R13 and the ticket's criteria: all met.
- Minor: a number of three digits in front of a title (`42-06-17 100 Nights`) is taken for the episode's number. Real names of files will show whether that is right more often than wrong.
- Minor: opened from a folder, what was heard is remembered by that browser alone until the service is there (ticket 19).
- Not tried: real Old Time Radio files.

## Notes

Append-only running log. Each entry dated.
