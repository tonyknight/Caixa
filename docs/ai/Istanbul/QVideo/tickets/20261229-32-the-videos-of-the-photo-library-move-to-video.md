---
id: 20261229-32-the-videos-of-the-photo-library-move-to-video
title: "The videos of the photo library move to `Video/`"
type: feature
priority: high
status: todo
created: 2026-12-29
updated: 2026-12-29
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

The move in Caixa, and one import for photos and videos.

## Acceptance criteria

- [ ] What would happen is said first: how many move, how many clips stay, which albums have videos.
- [ ] Every video is in one of the two places at every moment, and what was known of it is known afterwards.
- [ ] Stopped at each step in turn and started again, it ends the same.
- [ ] The undo of an earlier photo import takes no moved video with it.
- [ ] One import of a mixed folder sends photos to `Photos/` and videos to `Video/`, and one undo takes both out.

## Context

Requirements: D40, D43 to D45; R21.

## Subtasks

See the implementation plan.

## Implementation plan

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
