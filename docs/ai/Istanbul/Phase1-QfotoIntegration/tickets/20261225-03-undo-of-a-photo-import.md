---
id: 20261225-03-undo-of-a-photo-import
title: "Undo of a photo import"
type: feature
priority: high
status: todo
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ""
parent:
depends_on:
- 20261225-02-the-photos-importer
subtasks: []
---

## Description

An import of photos is undone like any other: the box is as it was, `Photos/` included.

## Acceptance criteria

- [ ] qfoto's database, settings, albums and people file are kept before an import and put back.
- [ ] Photos, thumbnails and faces the import brought are gone; what was there before is untouched and the gallery is right.
- [ ] The first import undone leaves no `Photos/`.
- [ ] An import that moved originals cannot be undone, says so before it begins and in the jobs list.

## Context

Requirements: D6, R5.

## Subtasks

Written with the implementation plan, when the ticket is reached.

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
