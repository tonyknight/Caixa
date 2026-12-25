---
id: 20261225-11-browsing-and-search
title: Browsing and search
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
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

- [ ] Artists, albums, songs, genres, decades; letters to jump; three columns side by side.
- [ ] The query's test cases pass, and each result matches a separate count.
- [ ] While typing, artists, albums and songs that match come first; Enter opens or plays.
- [ ] Back and forward work, and the sound goes on.

## Context

Requirements: R10, R12; The query.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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

- [ ] done

### T03: Three columns

Genre, artist and album side by side above the songs; each narrows the next, several can be chosen, and what is chosen is a query.

Files: `columns.js`, `views.js`, `page.js`, `page.css`, `tests/browser/browse.test.mjs`

Verify: as T02

- [ ] done

### T04: The search box

Its parts as tags, and suggestions: artists, albums and songs that match, then fields and values; Enter opens or plays the first.

Files: `suggest.js`, `box.js`, `page.js`, `page.css`, `tests/page/suggest.test.mjs`, `tests/browser/search.test.mjs`

Verify: as T01, and as T02

- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
