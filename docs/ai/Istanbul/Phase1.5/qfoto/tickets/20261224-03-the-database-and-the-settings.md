---
id: 20261224-03-the-database-and-the-settings
title: "The database and the settings"
type: feature
priority: high
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ""
parent:
depends_on:
- 20261224-01-a-place-of-its-own-for-qfoto
subtasks: []
---
## Description

The Schema's database at version 3, its migrations, the settings file, and the rule that only one
qfoto works on a library at a time.

## Acceptance criteria

- [ ] The Schema's conformance checks 1 to 12 pass.
- [ ] A version 1 and a version 2 database are brought to version 3 with nothing lost.
- [ ] Every key of `library.yaml` is read and written back, with the comments that explain them.
- [ ] A second qfoto on the same library says so and stops; a lock left by one that crashed does not block the next.
- [ ] When qfoto is done, the database is one file that opens from a read-only folder.
- [ ] A Python whose SQLite is older than 3.37 is told so in plain words.

## Context

D7, R3; Schema sections 4, 8, 9 and 10.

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
