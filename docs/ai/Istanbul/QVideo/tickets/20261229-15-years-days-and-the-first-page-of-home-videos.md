---
id: 20261229-15-years-days-and-the-first-page-of-home-videos
title: Years, days and the first page of home videos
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

The pages of a vault of home videos.

## Acceptance criteria

- [x] A year shows its days, a day its videos in their order.
- [x] The first page has the years, this day in other years, who is in most of them, and what is new.
- [x] The targets of R3 are met here as well.

## Context

Requirements: R9.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

The pages of years and days are there since ticket 4 and 11, but bare. What is missing: days with few videos each leave most of a line empty; a year is long and has nothing to jump along; a year and a day cannot be played as a whole; and the first page lacks this day in other years.

### T01: The days of a year side by side

Files: `tools/qvideo/src/qvideo/page/grid.js`, `letters.js`, `views.js`, `page.css`; `tools/qvideo/tests/browser/home.test.mjs`

Several short days share a line, each beneath its own heading and read one after the other; a year has its months to jump along; a year and a day have Play and Shuffle.

Verify: node --test tests/browser/home.test.mjs tests/browser/page.test.mjs tests/browser/artist.test.mjs

- [x] done

### T02: This day in other years

Files: `tools/qvideo/src/qvideo/page/values.js`, `views.js`; `tools/qvideo/tests/page/values.test.mjs`, `tests/browser/home.test.mjs`

The first page shows the days of this date in other years, the last first, each as a tile; `#view=today` has all of them with their videos.

Verify: node --test tests/page/values.test.mjs tests/browser/home.test.mjs tests/browser/dashboard.test.mjs

- [x] done

### T03: The targets of R3 for home videos

Files: `tools/qvideo/tests/speed/measure.mjs`

50,000 home videos, fast and slowed six times.

Verify: node tests/speed/measure.mjs <the two large vaults> --once

- [x] done

## Completion report

- **Outcome:** A year shows its days, those with few videos beside each other, with its months to jump along; a year and a day can be played as a whole; the first page has this day in other years.
- **Files:** page/grid.js, letters.js, views.js, values.js, core.js, page.css; tests/browser/home.test.mjs, tests/page/values.test.mjs.
- **Errors:** A browser test took the first tile of the first page for a year; since there is a film of today in the made-up vault it is this day in other years. The test names the years now.
- **Verify:** node --test tests/browser and tests/page: all pass. Speed at 50,000 home videos, fast and slowed six times: first stills 114 and 584 ms, a day after a click 19 and 104 ms, longest pause while scrolling 17 and 33 ms; every target met, for entertainment too.

## Review

Clean. Looked at by day, by night and on a phone.

## Notes

Append-only running log. Each entry dated.
