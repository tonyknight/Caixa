---
id: 20261227-09-a-playlist-whose-search-cannot-be-read-leaves-the
title: A playlist whose search cannot be read leaves the Playlists page empty
type: bug
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Phase1QAudio-b4: a playlist written by hand with a search that cannot be read, such as `nobody:knows`, leaves the Playlists page without any tiles, and its own page cannot be opened. The maintainer asked for it to be fixed on 2026-12-27.

## Acceptance criteria

- [x] The Playlists page shows all playlists, and that one says that its search cannot be read
- [x] Its own page opens and says what is wrong with the search, and in which file to correct it
- [x] A search for `playlist:` with its name finds nothing, and fails no more

## Context

`lists.js` (`rows`), `views.js` (`pictureOfList`, `playlist`).

## Implementation plan

Status: done
Current task: 

### T01: Say what is wrong with the search, and go on

- [x] T01
- **Files:** `page/lists.js`, `page/views.js`, `tests/browser/lists.test.mjs`
- **Verify:** `node --test tests/browser/lists.test.mjs tests/browser/side.test.mjs`
- [x] done

## Completion report

- **Outcome:** A playlist whose search cannot be read has no songs, and says so: on its tile, and on its page with the reason and the file to correct. All other playlists are there as always.
- **Files:** `page/lists.js` (`wrong`), `page/views.js`, `tests/browser/lists.test.mjs`.
- **Errors:** None.
- **Verify:** `node --test tests/browser/lists.test.mjs`: the new test failed before the change and passes after it; all page tests of qaudio passed.

## Review

2026-12-27: clean.

## Notes

Append-only running log. Each entry dated.
