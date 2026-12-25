---
id: 20261225-11-browsing-and-search
title: Browsing and search
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-05-the-speed-trial
- 20261225-10-covers-scan-and-rebuild
subtasks: []
---
## Description

The left panel, the columns, the query with its suggestions, and the address.

## Acceptance criteria

- [x] Artists, albums, songs, genres, decades; letters to jump; three columns side by side.
- [x] The query's test cases pass, and each result matches a separate count.
- [x] While typing, artists, albums and songs that match come first; Enter opens or plays.
- [x] Back and forward work, and the sound goes on.

## Context

Requirements: R10, R12; The query.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

Status: in-progress
Current task: T01

A query narrows any view: `#view=albums&q=genre:Jazz` is the albums with jazz, and `#q=genre:Jazz` a page of everything with it: artists, albums, songs. So genres, decades, years and the three columns need nothing of their own but queries, and what is shown is always what a query finds.

### T01: What recordings have in common, and any order

`values.js`: the names, albums, genres, years and kinds among some recordings, and how many have each. `sort.js`: recordings by any column, either way, what is not known last; the letter each place in a long list stands under. Each query against a count by SQL.

Files: `tools/qaudio/src/qaudio/page/values.js`, `sort.js`, `src/qaudio/index.py`, `tests/page/values.test.mjs`, `tests/page/counts.test.mjs`

Verify: `cd tools/qaudio && node --test 'tests/page/*.test.mjs'`

- [x] done

### T02: The views

The first page (what is new, everyone), genres, decades with their years, what a query finds, lists sorted by a click on a column, letters to jump along.

Files: `views.js`, `letters.js`, `list.js`, `tiles.js`, `rows.js`, `page.js`, `page.css`, `tests/browser/browse.test.mjs`

Verify: `cd tools/qaudio && node --test 'tests/browser/*.test.mjs'`

- [x] done

### T03: Three columns

Genre, artist and album side by side above the songs; each narrows the next, several can be chosen, and what is chosen is a query.

Files: `columns.js`, `views.js`, `page.js`, `page.css`, `tests/browser/browse.test.mjs`

Verify: as T02

- [x] done

### T04: The search box

Its parts as tags, and suggestions: artists, albums and songs that match, then fields and values; Enter opens or plays the first.

Files: `suggest.js`, `box.js`, `page.js`, `page.css`, `tests/page/suggest.test.mjs`, `tests/browser/search.test.mjs`

Verify: as T01, and as T02

- [x] done

## Completion report

- **Outcome:** The page has a first page (what is new, everyone), artists, albums, songs, genres and decades with their years; a query narrows any of them, and by itself is a page of everything it finds. Lists are sorted by a click on a column. Letters stand along long lists. Genre, artist and album can stand side by side above the songs. The search box shows the query as tags; while one types, artists, albums and songs that match come first, and Enter opens or plays the first.
- **Files:** `page/values.js`, `sort.js`, `letters.js`, `columns.js`, `suggest.js`, `box.js`, `views.js`, `list.js`, `tiles.js`, `rows.js`, `search.js`, `store.js`, `core.js`, `page.js`, `page.css`, `index.py`; tests `page/{values,counts,suggest}.test.mjs`, `browser/{browse,search,page}.test.mjs`, `speed/measure.mjs`.
- **Errors:** After a space, the next suggestion took a quarter of a second with 100,000 songs, as it counted everyone of every field; that is now counted once while nothing else is going on. The class `letters` was used twice.
- **Verify:** `node --test 'tests/page/*.test.mjs'`: 42 passed; `node --test 'tests/browser/*.test.mjs'`: 25 passed. 21 queries counted by SQL as well. `tests/speed/measure.mjs` with 100,000 songs: every target kept (a suggestion 24 ms, six times slower 206 ms).

## Review

2026-12-25. **Verdict: minors only.** Each acceptance criterion has a test of its own. Minor: what you were listening to comes to the first page with ticket 14, playlists on the left and among the suggestions with ticket 13; ordering 100,000 songs by title takes a sixth of a second the first time.

## Notes

Append-only running log. Each entry dated.
