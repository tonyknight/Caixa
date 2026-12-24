---
id: 20261224-07-import-copy-move-duplicates-and-the-log
title: "Import: copy, move, duplicates and the log"
type: feature
priority: medium
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ""
parent:
depends_on:
- 20261224-06-dates-names-and-collisions
subtasks: []
---
## Description

`qfoto import <folder> --to <Master Folder> [--move] [--dry-run]`: photos taken in on several workers,
safely, and able to be stopped and started again. Reads only the dates here; the rest of the metadata
is ticket 9.

## Acceptance criteria

- [ ] The small family ends in exactly the folders and names its expected results list.
- [ ] After a copy, the source is byte for byte what it was.
- [ ] After a move, only what the library holds byte for byte is gone from the source; sidecars go with their photos.
- [ ] Importing again adds nothing, also after a photo in the library was edited.
- [ ] Stopped at each step in turn and run again, it ends as if it had not been stopped.
- [ ] `--dry-run` says what would happen and writes nothing.
- [ ] Every file is transferred, skipped with a reason or failed with an error, in the summary and in the CSV log.
- [ ] exiftool is started once for each worker, not once for each photo; when it is missing, that is said once, with how to install it.

## Context

R5, D3, D5, D9, D23; Rules sections 3 and 5.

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
