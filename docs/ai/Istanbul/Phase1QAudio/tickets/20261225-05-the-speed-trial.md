---
id: 20261225-05-the-speed-trial
title: The speed trial
type: spike
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-04-the-index-and-a-bare-player
subtasks: []
---
## Description

Measure lists, search, first sound and the join between songs at 100,000 recordings, fast and slowed six times; tune.

## Acceptance criteria

- [x] The measurements of R4 are a test that can be run again, its results written here.
- [x] The silence between songs is measured by listening to what is played.
- [x] The targets of R4 are met, or what is missing is said.

## Context

Requirements: R4.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

Search is measured here, so the query and the finding are written here; the box one types in, and its suggestions, come with ticket 11.

### T01: The query, and finding what it asks for

Files: `tools/qaudio/src/qaudio/page/query.js`, `page/search.js`, `page/views.js`, `tests/page/query.test.mjs`, `tests/page/search.test.mjs`

`#q=…` lists what matches. Fields that need more than the index (lyrics, other credits, listening, playlists) follow with their tickets.

Verify: `node --test 'tools/qaudio/tests/page/*.test.mjs'`

- [x] done

### T02: The measurements of R4

Files: `tools/qaudio/tests/speed/measure.mjs`

At 100,000 recordings, fast and slowed six times. The silence is measured in the sound itself: two tones, played one after the other and recorded as they are heard.

Verify: `node tools/qaudio/tests/speed/measure.mjs <vault>`

- [x] done

### T03: What was too slow

Files: as the measurements say

Verify: as T02, and all page tests

- [x] done

## Completion report

- **Outcome:** every target of R4 is met at 100,000 recordings, most with much room. In milliseconds, on a fast computer / slowed six times: first artists on the screen 263 / 1,129; the list after a change of the query 14 / 98; an artist's page 17 / 107; an album's page 8 / 51; the sound after a click 22 / 125; longest pause while scrolling 17 / 50; silence between two songs 0.3 / 0.3. The query and the finding are written, for the fields that the index itself can answer; the box to type in comes with ticket 11.
- **Files:** `src/qaudio/page/query.js`, `search.js`, `views.js`, `store.js`, `tests/speed/measure.mjs`, `tests/page/query.test.mjs`, `tests/page/search.test.mjs`.
- **Errors:** none. The first visit to an artist took 249 ms slowed; what it needs is now made ready while the page rests.
- **Verify:** `node tests/speed/measure.mjs <vault>`: no target missed; `node --test tests/page` 27 passed.

## Review

2026-12-25. **Verdict: minors only.**

- The silence is measured in the recorded sound of two tones, in a served page: a page from a folder may not listen to what it plays. The player is the same.
- Minor: typing in the very first second after opening, on a slow computer, can take half a second once.

## Notes

Append-only running log. Each entry dated.
