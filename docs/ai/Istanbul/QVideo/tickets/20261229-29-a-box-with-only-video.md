---
id: 20261229-29-a-box-with-only-video
title: A box with only video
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

A box that has nothing else is a whole box.

## Acceptance criteria

- [x] The index, the people's pages and the find box are drawn for a box with only video.

## Context

Requirements: R19.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

The index of such a box is drawn as for audio alone. What is new here is that home videos bring identities, and entertainment none.

### T01: A box with videos and nothing else

Files: tests/test_video_only.py (new), web/tests/box-page.test.tsx, web/tests/e2e-video.test.ts, and what the tests show to be missing in caixa/

The index has the left bar, the dashboard and the find box, and is not called empty; with home videos everyone in them has a tile and a page and is found; with entertainment alone there is nobody. Messages that come later join it, an undo leaves nothing behind, a reset keeps the vaults and the way to them, and a vault that cannot be read is said to be there.

Verify: python -m pytest -q tests/test_video_only.py tests/test_audio_only.py tests/test_photos_only.py

- [x] done

## Completion report

- **Outcome:** A box with videos and nothing else is a whole box: its index has the left bar, the dashboard with the years of the videos, and the find box, and is not called empty. With home videos everyone in them has a tile, a page and is found; with entertainment alone there is nobody. Messages that come later join it, an undo leaves nothing behind, a reset keeps the vaults and the way to them, and a vault that cannot be read is said to be there. No code had to change: what audio alone needed serves both kinds since the tickets before.
- **Files:** tests/test_video_only.py (new), web/tests/box-page.test.tsx
- **Errors:** None.
- **Verify:** tests/test_video_only.py 5, tests/test_photos_only.py and tests/test_audio_only.py passed (14 together); the box page of the window 16 passed. Looked at such a box in a browser from the folder: dashboard, left bar and find box are right, and nothing was refused.

## Review

Clean. The acceptance criterion is met and tested.

## Notes

Append-only running log. Each entry dated.
