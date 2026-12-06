---
id: 20261206-04-rename-and-import
title: "Rename and import"
type: feature
priority: medium
status: todo
created: 2026-12-06
updated: 2026-12-06
closed:
notes: ""
parent:
depends_on: [20261206-03-look-for-names-in-one-go]
subtasks: []
---

## Description

`library.handoff` renames the ticked files (with edits), imports the folder's ready files with the organized import, scans again and reports what was renamed, imported and left; the import's warning says truly what happens to tags. Requirements R23, R24, D9.

## Acceptance criteria

- [ ] Refuses without `confirm`, when nothing is ticked, and for a folder not scanned
- [ ] Edited names are applied, renamed files are imported and their originals deleted, and a rescan says what is left
- [ ] The tags wording says: tags a model made are removed, the names' tags stay
- [ ] Command and protocol list

## Context

Requirements R16-R24 and D5-D9 (amended 2026-12-06); the plan approved 2026-12-06; the tickets 20261205-01 to 09 it builds on.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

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
