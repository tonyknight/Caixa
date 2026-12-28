---
id: 20261228-01-orange-numbers-on-the-left-without-a-background
title: Orange numbers on the left without a background
type: feature
priority: medium
status: done
created: 2026-12-28
updated: 2026-12-28
closed: 2026-12-28
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Asked for by the maintainer on 2026-12-28: the numbers on the left are to be bold and orange (#fa9237), and no more. The dark figures on an orange label of 20261227-06 clash with the theme.

## Acceptance criteria

- [x] The numbers on the left are bold, in #fa9237, with nothing behind them, by day and by night
- [x] On the entry that is chosen, whose background is blue, the number has the colour of its name, as orange cannot be read there

## Context

`page.css` (`.side .many`), R10 of the Requirements, 20261227-06. Orange on the light panel of the day has a contrast of 1.9, on the dark one of the night 6.0. `access.test.mjs` asks for 4.5 of every text: by day these numbers are excepted, and nothing else.

## Implementation plan

Status: done
Current task: 

### T01: Orange figures, and nothing behind them

- [x] T01
- **Files:** `page/page.css`, `tests/browser/side.test.mjs`, `tests/browser/access.test.mjs`, Requirements R10
- **Verify:** `node --test tests/browser/side.test.mjs tests/browser/access.test.mjs`
- [x] done

## Completion report

- **Outcome:** The numbers on the left are bold, in #fa9237, with nothing behind them, by day and by night. On the entry that is chosen the number has the colour of its name, as orange cannot be read on the blue there.
- **Files:** `page/page.css`, `tests/browser/side.test.mjs`, `tests/browser/access.test.mjs`, Requirements R10.
- **Errors:** None. By day the orange has a contrast of 1.9 on the light panel, less than the 4.5 that `access.test.mjs` asks for: these numbers alone are excepted there, by day only, as the maintainer chose the colour.
- **Verify:** `node --test tests/browser/side.test.mjs tests/browser/access.test.mjs`: the new test failed before the change and passes after it; all page tests of qaudio passed; looked at by day and by night, wide and narrow.

## Review

2026-12-28: clean.

## Notes

Append-only running log. Each entry dated.
