---
id: 20261224-06-dates-names-and-collisions
title: "Dates, names and collisions"
type: feature
priority: medium
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ""
parent:
depends_on:
- 20261224-02-made-up-photos-a-small-family-and-a-very-large
- 20261224-03-the-database-and-the-settings
- 20261224-05-the-speed-trial
subtasks: []
---
## Description

The one parser that reads every date, and the rules for folders, names, the three digits, partial
dates and names already taken.

## Acceptance criteria

- [ ] The parser passes its table of at least 20 date strings, valid and invalid.
- [ ] Every naming case in the Rules, section 10, passes, partial dates included.
- [ ] The results are the same under other system languages and time zones.
- [ ] 50 files with one name and 10 workers: none lost, none overwritten.
- [ ] Names that differ only in case do not overwrite each other on a disk that ignores case.

## Context

R5, D5, D13; Rules sections 2 to 4 and 10.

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
