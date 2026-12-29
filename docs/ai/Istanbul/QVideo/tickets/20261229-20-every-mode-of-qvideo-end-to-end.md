---
id: 20261229-20-every-mode-of-qvideo-end-to-end
title: Every mode of qvideo, end to end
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

From the folder and served, light and dark, by keyboard, read aloud, on a small laptop.

## Acceptance criteria

- [x] The page's tests pass from the folder and served.
- [x] No control is without a name, and everything can be reached by keyboard.
- [x] No request leaves the page.

## Context

Requirements: R16.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

The page is walked as a person would, in every mode there is, and then without a mouse. What the walks find is put right in the page.

### T01: From folders of videos to the page, in every mode

Files: tests/browser/modes.test.mjs; what it finds in src/qvideo/page

The made-up videos are taken in by the command. Then one visit that uses all there is: from the folder, served and served read-only, by day and by night, on a telephone, a tablet, a small laptop and a large screen. Nothing is cut off, nothing goes wrong, no request leaves the page, and without scripts the page says what the folder is.

Verify: node --test tests/browser/modes.test.mjs

- [x] done

### T02: Without a mouse, and read aloud

Files: tests/browser/access.test.mjs; what it finds in src/qvideo/page

In every view: each control has a name, all text stands out by day and by night, Tab reaches everything and the focus is seen, and a whole visit by the keys alone.

Verify: node --test tests/browser/access.test.mjs

- [x] done

### T03: What a browser leaves out, and the speed once more

Files: src/qvideo/page/screen.js, player.js; tests/browser/kinds.test.mjs; tests/speed/measure.mjs

The page says so when a browser plays a video without its sound. R3 is measured again at 50,000 videos.

Verify: node --test tests/browser/kinds.test.mjs; node tests/speed/measure.mjs --once

- [x] done

## Completion report

- **Outcome:** The whole visit passes from the folder, served and served read-only, by day and by night, at five sizes from a telephone to a large screen. Every control has a name, all text stands out, everything is reached by keyboard, and no request leaves the page. Speed at 50,000 videos measured again: every target of R3 met.
- **Files:** tests/browser/modes.test.mjs and access.test.mjs (new); page: page.css, rows.js (Steps), grid.js, tiles.js, player.js, page.js, store.js; index.py; Rules section 10; tests kinds, page, test_index
- **Errors:** Found and put right: Full screen was cut off on an upright tablet; on a telephone the button for another player lay on the slider; hundreds of videos were hundreds of stops for Tab (now one, with the arrow keys inside); a playlist did not show that it has the focus; the end of a page lay beneath the small video; a video played without its sound said nothing. One older check of kinds.test.mjs expected a sentence that ticket 12 had changed.
- **Verify:** modes 7 of 7, access 5 of 5, kinds 4 of 4, the other browser tests touched pass; page tests 63 of 63; test_index and test_documents 13 passed; mypy no issues in 72 files; measure.mjs --once at 50,000: all within targets

## Review

Clean. Safari and Firefox are left to the maintainer, with the testing guide of ticket 21 (R16).

## Notes

Append-only running log. Each entry dated.
