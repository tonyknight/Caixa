---
id: 20261224-09-reading-all-the-metadata
title: Reading all the metadata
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

All 67 tags into the database, by the Schema's order, with where each value came from and what
disagreed with it; from the photo, its sidecars, and videos.

## Acceptance criteria

- [ ] Conformance check 13 passes: all 67 tags, a photo with only XMP, and one with a sidecar.
- [ ] Each value's source is recorded, and values that disagreed are kept.
- [ ] Which tag feeds which column is data (`cx_value_sources.json`), and every `cx_` column is in it.
- [ ] A video dated only in UTC uses the zone in the video, else the library's.
- [ ] A photo that cannot be read is reported, and the others are read.

## Context

R6, D3, D15; Schema sections 5 to 7; Rules sections 4 and 8.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: From tags to columns, with their sources and conflicts
Files: `src/qfoto/data/cx_value_sources.json` (every column, and the camera boilerplate), `src/qfoto/metadata.py`, `tests/test_metadata.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

### T02: Keywords, nested tags, people and regions
Files: `src/qfoto/metadata.py`, `src/qfoto/nested.py` (tags in six schemes), `tests/test_nested.py`, `tests/test_metadata.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [ ] done

### T03: Into the database, during an import; the 67 tags
Files: `src/qfoto/rows.py`, `src/qfoto/intake.py`, `src/qfoto/dump.py` (the canonical dump, Schema section 10), `tests/photos/all tags.json`, `tests/test_67_tags.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
