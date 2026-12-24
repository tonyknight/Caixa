---
id: 20261224-11-scan-and-rebuild
title: "Scan and rebuild"
type: feature
priority: medium
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ""
parent:
depends_on:
- 20261224-10-thumbnails-video-stills-and-face-pictures
subtasks: []
---
## Description

`qfoto scan` keeps the library in step with its files, and files undated photos that have gained a
date. `qfoto rebuild` makes the database again from the files.

## Acceptance criteria

- [ ] Every row of the scan table in the Rules, section 6, has a test.
- [ ] A photo in `Undated/` given a date by exiftool is in its dated folder after a scan, with the same link, in the same albums; nothing else is moved.
- [ ] In a folder qfoto did not make, no file is moved unless `file_undated` is on.
- [ ] A second scan with nothing changed writes nothing.
- [ ] With the drive missing, nothing is deleted.
- [ ] `rebuild` gives the same canonical dump, and keeps the old database until the new one is complete.

## Context

R8, D8, D14; Rules section 6.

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
