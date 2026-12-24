---
id: 20261224-08-jpegs-from-heic-raw-and-tiff
title: JPEGs from HEIC, RAW and TIFF
type: feature
priority: medium
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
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

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: Upright pictures, and regions that turn with them
Files: `src/qfoto/pictures.py` (opening any photo upright), `src/qfoto/regions.py`, `tests/test_pictures.py`, `tests/test_regions.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [ ] done

### T02: A JPEG that can stand alone
Files: `src/qfoto/convert.py`, `src/qfoto/data/exiftool.config` (the fingerprint's XMP name), `src/qfoto/exiftool.py`, `src/qfoto/intake.py`, `tests/test_convert.py`, `tests/test_intake.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
