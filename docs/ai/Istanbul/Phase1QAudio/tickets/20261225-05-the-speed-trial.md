---
id: 20261225-05-the-speed-trial
title: The speed trial
type: spike
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-04-the-index-and-a-bare-player
subtasks: []
---
## Description

Measure lists, search, first sound and the join between songs at 100,000 recordings, fast and slowed six times; tune.

## Acceptance criteria

- [ ] The measurements of R4 are a test that can be run again, its results written here.
- [ ] The silence between songs is measured by listening to what is played.
- [ ] The targets of R4 are met, or what is missing is said.

## Context

Requirements: R4.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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

- [ ] done

### T03: What was too slow

Files: as the measurements say

Verify: as T02, and all page tests

- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
