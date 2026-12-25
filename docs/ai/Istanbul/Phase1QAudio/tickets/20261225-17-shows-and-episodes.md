---
id: 20261225-17-shows-and-episodes
title: Shows and episodes
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-12-the-artist-s-and-the-album-s-page-and-the-whole
subtasks: []
---
## Description

The second purpose: the show in the centre, episodes by date, and playing for listening to speech.

## Acceptance criteria

- [ ] Episodes are filed and dated by D17.
- [ ] A show's page has its years, its episodes by date and its cast.
- [ ] Each episode goes on where it was stopped, after the browser was closed too.
- [ ] Speed, back and forward, the mark for what was heard, and the next episode after it.

## Context

Requirements: D8, D17; R11, R13.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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
- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
