---
id: 20261225-14-what-you-did-with-it
title: What you did with it
type: feature
priority: medium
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

Apple Music's file, and the Years view.

## Acceptance criteria

- [x] Added, plays, last played, stars and playlists are read from the export and matched; the rest is counted and named in the log.
- [x] It outlives a rebuild.
- [x] The Years view shows what was added in a year, and what of it was played most.

## Context

Requirements: R15.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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
- [x] done

## Completion report

- **Outcome:** `qaudio history <file> --to <vault>` takes over when each song was added, its plays, the last of them, its stars, and the playlists, from the library file of Apple Music or iTunes. A song is found by the place its file had, else by title and artist; what is not found is named in the log. It is kept in `listening.json` and outlives a rebuild. On the page: `added:`, `played:`, `plays:`, `stars:` and `heard:` in the query and the suggestions; columns for plays and stars; the Years view; albums by plays; what was played most on an artist's page; what was played lately on the first page, where also what this browser played counts.
- **Files:** `listening.py`, `history.py`, `m3u.py`, `rebuild.py`, `index.py`, `cli.py`, `telling.py`, `1.sql`; `page/store.js`, `search.js`, `sort.js`, `values.js`, `suggest.js`, `list.js`, `letters.js`, `views.js`, `page.js`, `core.js`, `page.css`; Rules (section 13), Schema; tests `test_history.py`, `test_index.py`, `page/listening.test.mjs`, `browser/years.test.mjs`.
- **Errors:** A playlist whose title has a `/` was written into a folder of its own (also from an `.m3u` list, ticket 13): corrected, with tests. The first suggestions became slow with 100,000 songs, as the dates of plays were counted beforehand: they are counted when asked for.
- **Verify:** `pytest tests/test_history.py tests/test_index.py tests/test_rebuild.py tests/test_cli.py tests/test_schema.py tests/test_documents.py tests/test_m3u.py`: 58 passed; `node --test 'tests/page/*.test.mjs'`: 61 passed; `node --test 'tests/browser/*.test.mjs'`: 46 passed; `mypy`: clean. A library file of 100,000 songs is taken over in 20 s. Speed of the page: every target kept in the middle of three runs.

## Review

2026-12-25. **Verdict: minors only.** Minor: a smart playlist comes as the songs it had, not as a query; *Loved* is not taken, as the requirements name stars only; two different libraries with the same song keep the higher count, not the sum; a new column, `stars_given_at`.

## Notes

Append-only running log. Each entry dated.
