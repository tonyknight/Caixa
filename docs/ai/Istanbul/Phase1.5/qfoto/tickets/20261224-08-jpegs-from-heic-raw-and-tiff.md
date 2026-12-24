---
id: 20261224-08-jpegs-from-heic-raw-and-tiff
title: JPEGs from HEIC, RAW and TIFF
type: feature
priority: medium
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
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

- [x] Each converted photo is full size, upright, quality 95, with its own colour profile, its metadata and the source's fingerprint.
- [x] A RAW gives its camera's full-size JPEG when it has one, else is developed by `rawpy`, else is left and reported.
- [x] Of a RAW and JPEG pair, only the JPEG is taken, and the RAW is reported as left.
- [x] No original of a converted photo is ever removed, also in a move; the summary says how many and where.
- [x] The same HEIC taken in again is recognized.
- [x] Faces marked in a turned photo are in the right place in the JPEG.

## Context

D10 to D12; Rules section 5.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: Upright pictures, and regions that turn with them
Files: `src/qfoto/pictures.py` (opening any photo upright), `src/qfoto/regions.py`, `tests/test_pictures.py`, `tests/test_regions.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

### T02: A JPEG that can stand alone
Files: `src/qfoto/convert.py`, `src/qfoto/data/exiftool.config` (the fingerprint's XMP name), `src/qfoto/exiftool.py`, `src/qfoto/intake.py`, `tests/test_convert.py`, `tests/test_intake.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** HEIC, RAW and TIFF come in as a JPEG: full size, upright, quality 95 with every pixel's own colour (4:4:4), the photo's profile, everything exiftool can carry over, and the source's fingerprint in its XMP. A RAW gives the very bytes of its camera's full-size JPEG when that is upright; else it is turned; without one, rawpy develops it; without rawpy it is left and said. Marked faces turn with the picture. Originals are never removed, and the summary counts them and says where they are.
- **Files:** `src/qfoto/pictures.py`, `regions.py`, `convert.py`, `data/exiftool.config`, `exiftool.py`, `intake.py`, `metadata.py`, `data/cx_value_sources.json`; `tests/test_pictures.py`, `test_regions.py`, `test_convert.py`.
- **Errors:** exiftool tells how many files it updated where it tells its errors; only real errors count now. A RAW held on its side was taken for one its camera had turned: the RAW's own stored size now decides.
- **Verify:** `python -m pytest -q tests`: 231 passed; `python -m mypy`: no issues.

## Review

2026-12-24, in session. **Verdict: clean, two minors.**

- *Minor:* only the first page of a TIFF with several pages comes in. The original stays where it was, so nothing is lost; the testing guide says so.
- *Minor:* the RAW files of the tests are made up (DNG). Real CR2, CR3, NEF and ARW files are for the maintainer's trial.

## Notes

Append-only running log. Each entry dated.
