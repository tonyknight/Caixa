---
id: 20261224-09-reading-all-the-metadata
title: Reading all the metadata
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

All 67 tags into the database, by the Schema's order, with where each value came from and what
disagreed with it; from the photo, its sidecars, and videos.

## Acceptance criteria

- [x] Conformance check 13 passes: all 67 tags, a photo with only XMP, and one with a sidecar.
- [x] Each value's source is recorded, and values that disagreed are kept.
- [x] Which tag feeds which column is data (`cx_value_sources.json`), and every `cx_` column is in it.
- [x] A video dated only in UTC uses the zone in the video, else the library's.
- [x] A photo that cannot be read is reported, and the others are read.

## Context

R6, D3, D15; Schema sections 5 to 7; Rules sections 4 and 8.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: From tags to columns, with their sources and conflicts
Files: `src/qfoto/data/cx_value_sources.json` (every column, and the camera boilerplate), `src/qfoto/metadata.py`, `tests/test_metadata.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

### T02: Keywords, nested tags, people and regions
Files: `src/qfoto/metadata.py`, `src/qfoto/nested.py` (tags in six schemes), `tests/test_nested.py`, `tests/test_metadata.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

### T03: Into the database, during an import; the 67 tags
Files: `src/qfoto/rows.py`, `src/qfoto/intake.py`, `tests/dump.py` (the canonical dump, Schema section 10), `tests/photos/all tags.json`, `tests/test_67_tags.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** an import reads everything the Schema lists into the database: values by their order, each with its source, and those that disagreed beside them; keywords, tags of six programs, people and face regions; from the photo, its sidecars and videos. Which tag feeds which column is data.
- **Files:** `src/qfoto/metadata.py`, `nested.py`, `regions.py`, `rows.py`, `intake.py`, `exiftool.py`, `data/cx_value_sources.json`; `tests/test_metadata.py`, `test_nested.py`, `test_67_tags.py`, `dump.py`, `photos/all tags.json`.
- **Errors:** photo sizes were asked for by a name exiftool did not give; reading the expected rows showed it. A name that a second program gives the same face was lost; it is a conflict now.
- **Verify:** `python -m pytest -q tests`: 335 passed; `python -m mypy`: no issues. For each of the 67 tags, changing it in the photo changes the rows.

## Review

2026-12-24, in session. **Verdict: clean, two minors.**

- *Minor:* a caption written only in a language other than the default (`x-default`) is not read, as the Schema says.
- *Minor:* numbers count as the same when they differ only by rounding (0.1 % for aperture and exposure, about a metre for a position), so rounding is not shown as a disagreement.

## Notes

Append-only running log. Each entry dated.
