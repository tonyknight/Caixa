---
id: 20261225-14-what-you-did-with-it
title: What you did with it
type: feature
priority: medium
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

Apple Music's file, and the Years view.

## Acceptance criteria

- [ ] Added, plays, last played, stars and playlists are read from the export and matched; the rest is counted and named in the log.
- [ ] It outlives a rebuild.
- [ ] The Years view shows what was added in a year, and what of it was played most.

## Context

Requirements: R15.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

`qaudio history <file> --to <vault>` reads the library file that Apple Music and iTunes export. Each song of it is matched by where its file was (as the import log has it, or the vault itself), if title or length agree; else by title and artist, if album or length agree. When it was added, how often it was played, when last, and its stars are kept by the recording's fingerprint in `cx_listening` and in `listening.json`, so a rebuild loses nothing. Its playlists become files in `Playlists/`. The page gets it in small pieces of its own (`listening/<n>.js`), as a play changes them often, and shows it in lists, in the query, year by year, on the artist's page and on the first page.

### T01: The library file is read and matched, and outlives a rebuild

- Files: `listening.py`, `history.py`, `m3u.py`, `rebuild.py`, `data/schema/1.sql`, `docs/(2026-12-25) qaudio Schema.md`, `docs/(2026-12-25) qaudio Rules.md`, `tests/test_history.py`
- Verify: `pytest tests/test_history.py tests/test_rebuild.py tests/test_schema.py tests/test_m3u.py`
- [x] done

### T02: Its playlists, and the command

- Files: `history.py`, `cli.py`, `telling.py`, `tests/test_history.py`, `tests/test_cli.py`
- Verify: `pytest tests/test_history.py tests/test_cli.py`
- [x] done

### T03: Plays, stars and dates in the query, the lists and the suggestions

- Files: `index.py`; `page/store.js`, `search.js`, `sort.js`, `values.js`, `suggest.js`, `list.js`, `page.js`; `tests/large_vault.py`, `tests/test_index.py`, `tests/page/listening.test.mjs`
- Verify: `pytest tests/test_index.py`; `node --test 'tests/page/*.test.mjs'`
- [x] done

### T04: The years, what was played most, and what was played lately

- Files: `page/values.js`, `views.js`, `page.js`, `page.css`, `tests/page/listening.test.mjs`, `tests/browser/years.test.mjs`
- Verify: `node --test 'tests/page/*.test.mjs' 'tests/browser/*.test.mjs'`
- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
