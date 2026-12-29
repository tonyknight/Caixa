---
id: 20261229-10-scan-and-rebuild
title: "Scan and rebuild"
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

Keeping the vault in step with its files, and making the database again from them.

## Acceptance criteria

- [ ] A file that was renamed, moved, added or taken away is found, and keeps its stars, plays and playlists.
- [ ] What waits in `Unsorted/` or `Undated/` is filed once its name says enough; nothing else is moved.
- [ ] A second scan writes nothing.
- [ ] After deleting the database, `rebuild` brings everything back.

## Context

Requirements: D25; R7.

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
