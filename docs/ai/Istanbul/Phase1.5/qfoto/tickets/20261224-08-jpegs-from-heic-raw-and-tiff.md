---
id: 20261224-08-jpegs-from-heic-raw-and-tiff
title: "JPEGs from HEIC, RAW and TIFF"
type: feature
priority: medium
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ""
parent:
depends_on:
- 20261224-07-import-copy-move-duplicates-and-the-log
subtasks: []
---
## Description

What browsers cannot show comes in as a JPEG that can stand alone as the library's only copy. The
original stays where it was.

## Acceptance criteria

- [ ] Each converted photo is full size, upright, quality 95, with its own colour profile, its metadata and the source's fingerprint.
- [ ] A RAW gives its camera's full-size JPEG when it has one, else is developed by `rawpy`, else is left and reported.
- [ ] Of a RAW and JPEG pair, only the JPEG is taken, and the RAW is reported as left.
- [ ] No original of a converted photo is ever removed, also in a move; the summary says how many and where.
- [ ] The same HEIC taken in again is recognized.
- [ ] Faces marked in a turned photo are in the right place in the JPEG.

## Context

D10 to D12; Rules section 5.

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
