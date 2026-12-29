---
id: 20261229-04-a-darker-orange-for-the-numbers-on-the-left-by-day
title: A darker orange for the numbers on the left by day
type: feature
priority: medium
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

What is this ticket and why does it exist?

## Acceptance criteria

- [x] By day the numbers on the left are a darker orange of the same hue, with a contrast of at least 4.5 to 1 against the panel.
- [x] By night they are #fa9237 as before.

## Context

#fa9237 on the light panel has a contrast of 1.9 to 1, which is hard to read; on the dark one 6 to 1. The maintainer asked for a darker one by day (2026-12-29).

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: Two oranges

- Files: `src/qaudio/page/page.css`, `tests/browser/side.test.mjs`, Requirements R10
- Verify: `node --test tests/browser/side.test.mjs`

- [x] T01
- [x] done

## Completion report

- **Outcome:** By day the numbers are #a34c00, 4.8 to 1 against the panel; by night #fa9237 as before.
- **Files:** `page.css`, `tests/browser/side.test.mjs`, Requirements R10
- **Errors:** None.
- **Verify:** `node --test tests/browser/*.test.mjs`: 126 passed; seen in a screenshot.

## Review

2026-12-29: clean.

## Notes

Append-only running log. Each entry dated.
