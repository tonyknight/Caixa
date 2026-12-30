---
id: 20261230-01-qaudio-the-queue-is-too-narrow-on-a-telephone
title: 'qaudio: the queue is too narrow on a telephone'
type: bug
priority: low
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Fixes backlog bug QVideo-b1.

Found while the same panel was made for qvideo. Below 760 pixels qaudio's queue should fill the screen; it is only as wide as its text (84 of 360 pixels in Chromium), because justify-self: end from the rule for 999 pixels still applies to it. In tools/qaudio/src/qaudio/page/page.css add justify-self: stretch to .coming in the rule for 760 pixels, as qvideo has it.

## Acceptance criteria

- [x] On a telephone the queue of qaudio fills the screen, as in qvideo.

## Implementation plan

Status: done
Current task: 

One rule of the page, and a test that measures the panel.

### T01: The queue fills a small screen

Files: tools/qaudio/src/qaudio/page/page.css, tools/qaudio/tests/browser/queue.test.mjs

justify-self: stretch below 760 pixels.

Verify: node --test tools/qaudio/tests/browser/queue.test.mjs

- [x] done

## Completion report

- **Outcome:** On a telephone the queue of qaudio fills the screen.
- **Files:** tools/qaudio/src/qaudio/page/page.css, tools/qaudio/tests/browser/queue.test.mjs
- **Errors:** None.
- **Verify:** The new test measured 84 of 360 pixels before and the whole screen after; queue and modes in Chromium: 13 passed.

## Review

Clean.

## Notes

Append-only running log. Each entry dated.
