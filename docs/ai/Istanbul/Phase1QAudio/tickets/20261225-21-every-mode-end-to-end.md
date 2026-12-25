---
id: 20261225-21-every-mode-end-to-end
title: Every mode, end to end
type: feature
priority: medium
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-19-the-service
- 20261225-20-the-command-and-the-questions
subtasks: []
---
## Description

From the folder and served, light and dark, by keyboard, with a screen reader's names, on a small laptop.

## Acceptance criteria

- [x] The whole way, from an import to a playlist, is walked in each mode.
- [x] Every control has a name, a visible focus and enough contrast.
- [x] Nothing is asked of anyone from the page.

## Context

Requirements: R19.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: Without a mouse, by day and by night
- Files: `tests/browser/access.test.mjs` (new); `src/qaudio/page/*.js`, `page.css` where it finds something.
- Every view there is, served as a library of music and radio with texts, notes, playlists and open questions: each control has a name for a screen reader; all text has a contrast of 4.5 at least, and what shows a control 3; Tab goes everywhere, in order, and the focus is always seen. A whole visit with the keys alone.
- Verify: `node --test tests/browser/access.test.mjs`
- [x] done

### T02: The whole way in every mode
- Files: `tests/browser/modes.test.mjs` (new); the page where it finds something.
- `qaudio import` of the made-up music and radio into two vaults of a library, then artist, album, playing, search, three columns, a show, the queue and a playlist: from the folder, served, and served read-only, by day and by night, at the widths of small laptops, a large screen, a tablet and a telephone. Nothing is cut off, nothing goes wrong, and nothing is asked of anywhere else. Without scripts the page says what the folder is and how it is arranged.
- Verify: `node --test tests/browser/modes.test.mjs`
- [x] done

### T03: Fast still
- Files: `tests/speed/measure.mjs`, and what turns out slow; Requirements R4 has the limits.
- The speed of the page measured again on the very large vault, as built now; the time of a scan of a vault with thousands of `about.md`.
- Verify: `node tests/speed/measure.mjs <large vault> --once`, three times; the time of `qaudio scan`
- [x] done

## Completion report

- **Outcome:** The whole way, from the import by command to a playlist, is walked by a test from the folder, served, and served read-only, by day and by night, from a telephone to a large screen; nothing is cut off, goes wrong, or is asked of anywhere else. Every control has a name, text stands out by 4.5 to 1 and more, and all of it can be done with the keys alone. The page is as fast as it was, and a scan with 5,000 texts takes a second.
- **Files:** new `tests/browser/access.test.mjs`, `tests/browser/modes.test.mjs`; `page.css`, `bar.js`.
- **Errors:** Found and corrected: with the queue open, an upright tablet had no room left for the page (the queue lies over it now); Previous and Next could be pressed with nothing playing; letters on half of the coloured tiles, a marked line of a menu, "not" in a search and the queue's title stood out too little.
- **Verify:** All 20 browser files and the page's unit tests passed, Python suite 595 passed, mypy clean (68 files). Speed measured three times, the middle one inside every limit of R4.

## Review

2026-12-25. **Verdict: minors only.** Each acceptance criterion has a test that walks it. Minor: Firefox and Safari are not here to be tried; the testing guide of ticket 22 lists what to try there by hand, the exact joins above all. Minor: one speed value of one run in three was above its limit on the computer that is made six times slower.

## Notes

Append-only running log. Each entry dated.

### 2026-12-25
Speed on 100,000 songs, three runs, the middle one: first artists 344 ms (818 ms on a computer six times slower), a change of the query 18 (128), another order 17 (211), an artist's page 17 (133), sound after a click 17 (82), silence between two songs 0.3 ms. All inside R4; in one of the three runs another order took 388 of 300 ms on the slower one. A scan of 2,500 songs with 5,000 about.md: 1.9 s when all of them are new, 0.9 s when nothing is.
