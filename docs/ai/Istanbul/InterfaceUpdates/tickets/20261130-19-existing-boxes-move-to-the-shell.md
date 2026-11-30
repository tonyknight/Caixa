---
id: 20261130-19-existing-boxes-move-to-the-shell
title: "Existing boxes move to the shell"
type: feature
priority: medium
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on:
- 20261130-10-the-dashboard
- 20261130-11-identities-pages
- 20261130-13-group-texts-and-mail-sections
- 20261130-15-the-identity-page
subtasks: []
---

## Description

Existing boxes move to the shell on the first redraw after updating, removing only the old files
Caixa recorded, with undo and reset aware of the new ones.

## Acceptance criteria

- [ ] An existing box is redrawn as the shell on its first redraw.
- [ ] Chattr's old index, person and group pages are removed only when Caixa recorded them.
- [ ] Undo and reset know the shell's files.

## Context

Requirements: R14.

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
