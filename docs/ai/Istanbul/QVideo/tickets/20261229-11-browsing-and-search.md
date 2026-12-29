---
id: 20261229-11-browsing-and-search
title: Browsing and search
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

The left panel, the query and its suggestions, the address, and the dashboard of a vault of entertainment.

## Acceptance criteria

- [x] Artists, titles, decades, genres and playlists on the left, each with how many there are.
- [x] The query of the Requirements works, and each result matches a separate count.
- [x] The first page is a dashboard, and all of it leads to what it speaks of.

## Context

Requirements: R8, R10; the query.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

The search box, the counts on the left, the dashboard and the orders are those of qaudio, spoken of videos. Playlists stand on the left from ticket 13 on, which reads them; the first page of home videos is ticket 15. The strip of ten pictures is shown when the pointer moves over a still.

### T01: What videos have in common, and their orders

Files: `src/qvideo/page/{values,sort}.js`, `tests/page/values.test.mjs`

Artists, people, subjects, genres, years, kinds, with how many have each; those with the most; the years for a chart; any order.

Verify: `node --test tests/page/*.test.mjs`

- [x] done

### T02: Suggestions

Files: `src/qvideo/page/{suggest,box}.js`, `tests/page/suggest.test.mjs`

While one types: who and what is called so, then values and fields.

Verify: `node --test tests/page/*.test.mjs`

- [x] done

### T03: Each query against a separate count

Files: `tests/page/counts.test.mjs`

Both kinds of vault, by SQL.

Verify: `node --test tests/page/*.test.mjs`

- [x] done

### T04: The page

Files: `src/qvideo/page/{page,views,dashboard,grid}.js`, `page.css`, `src/qvideo/pages.py`

The box above, counts on the left, genres, decades, what a query finds, the dashboard, letters, the strip.

Verify: `node --test tests/browser/*.test.mjs`

- [x] done

### T05: Speed again

Files: `tests/speed/measure.mjs`

The targets of R3 hold with all of this.

Verify: `node tests/speed/measure.mjs <the two vaults of 50,000> --once`

- [x] done

## Completion report

- **Outcome:** The page has a search box that suggests artists, people, subjects, videos, fields and values while one types; the counts of every view on the left in orange; genres and decades; what a query finds with its artists and any order; letters to jump along; a dashboard for entertainment; and ten moments of a video when the pointer moves over its still. The first page of home videos has the same figures with a line of the last years for now (ticket 15 finishes it).
- **Files:** tools/qvideo/src/qvideo/page/{values,sort,suggest,box,dashboard}.js new; page, views, grid, store, reading, page.css, pages.py; tests/page/{values,suggest,counts}, tests/browser/{search,side,dashboard}; tests/speed/measure.mjs
- **Errors:** The count by SQL showed that titles were no longer searched in the part of a vault where an artist has two videos of one year (from ticket 5): fixed, with a test. The dashboard took 389 ms on a slow computer: the most watched are now picked without sorting all videos, 252 ms.
- **Verify:** 49 page tests, 23 browser tests, 21 Python tests of the page and the scan, mypy clean; speed with 50,000 videos of both kinds: every target of R3 met

## Review

Each query of the Requirements that can be asked now matches a count by SQL in both kinds of vault, and each value its query. Playlists on the left come with ticket 13 and are checked there. Critical 0, Important 0, Minor 0.

## Notes

Append-only running log. Each entry dated.
