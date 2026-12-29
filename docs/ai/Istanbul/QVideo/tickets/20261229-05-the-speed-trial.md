---
id: 20261229-05-the-speed-trial
title: The speed trial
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

The targets of R3 measured on the very large library, fast and slowed; and what each browser plays.

## Acceptance criteria

- [x] Each target of R3 is measured, and met or tuned until it is.
- [x] Which videos of D14 Chromium plays is found by trying, and what cannot be tried here is on the maintainer's list.

## Context

Requirements: R3, D14.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

Measured as qaudio is. The query and the search come now, as one target is about them; the panel, the suggestions and the rest of browsing stay in ticket 11.

### T01: The query and the search

Files: ['tools/qvideo/src/qvideo/page/query.js', 'tools/qvideo/src/qvideo/page/search.js', 'tools/qvideo/tests/page/']

Reading, writing and finding, for every field of the query table that the index has already. `#q=…` shows what it finds.

Verify: node --test tests/page/*.test.mjs

- [x] done

### T02: Measuring

Files: ['tools/qvideo/tests/speed/measure.mjs', 'tools/qvideo/src/qvideo/page/']

Every target of R3 in both vaults, fast and slowed six times, and tuned until it is met.

Verify: node tests/speed/measure.mjs <vault>

- [x] done

### T03: What plays

Files: ['tools/qvideo/tests/speed/plays.mjs', 'tools/qvideo/docs/']

A film of every kind of D14, tried in Chromium: whether it moves, and whether it is heard. The table of the Rules set right; what cannot be tried here goes on the list of the maintainer.

Verify: node tests/speed/plays.mjs

- [x] done

## Completion report

- **Outcome:** Every target of R3 is met at 50,000 videos, in a vault of music videos and in one of home videos, without tuning: first stills after 0.16 s (slowed six times 1.2 s), a new list 0.01 s (0.07), an artist, day or person 0.02 s (0.11), a moving picture 0.23 s (0.31), the longest pause while scrolling 0.02 s (0.05). The query and the search are there. A page tries every kind of film in whatever browser opens it: Chromium plays all that the Rules call playable. Of H.265 it plays the sound alone, which the page notices.
- **Files:** `tools/qvideo/src/qvideo/page/query.js`, `search.js`, `tests/speed/measure.mjs`, `tests/kinds_page.py`, `tests/browser/kinds.test.mjs`, the Rules section 10
- **Errors:** H.264 with 10 bits or 4:2:2 and Matroska were called unplayable; Chromium plays them, so they are now `some`
- **Verify:** `node tests/speed/measure.mjs` with both vaults: no target missed; 31 page tests, 8 in the browser, 78 Python tests

## Review

2026-12-29, in session. **Verdict: clean.** What cannot be tried here, Safari and Firefox, is on the maintainer`s list in the Notes. The films measured with are small; real ones from a slow disk may take longer to begin.

## Notes

Append-only running log. Each entry dated.

### 2026-12-29
For the maintainer to try: `python tests/kinds_page.py <folder>`, and the page it makes opened in Safari and in Firefox. What they play goes into the Rules, section 10.
