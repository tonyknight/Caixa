---
id: 20261225-10-covers-scan-and-rebuild
title: Covers, scan and rebuild
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-08-conversion-and-loudness
- 20261225-09-names-brought-together
subtasks: []
---
## Description

Pictures in two sizes, each kept once; and keeping the vault in step with its files.

## Acceptance criteria

- [ ] The cover in the file, else beside it; the same picture is kept once.
- [ ] Corrected tags, moved and renamed files, new and missing ones are found by a scan; what was unsorted and is no longer is filed.
- [ ] A second scan with nothing changed writes nothing.
- [ ] After deleting the database, a rebuild gives the same vault.

## Context

Requirements: D18; R7, R8.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

What a picture in a file is, is known when its tags are read: the start of its SHA-256 goes into the recording's row. So only one file of each album is opened again, for the two sizes. A picture beside the songs is remembered with its size and time, so that a scan with nothing new reads none.

What cannot be read from the files again is when a song came in, with which import, and what it was converted from. That goes into `.qaudio/imports.jsonl`, a line for each, from which a rebuild takes it.

### T01: Covers

Files: `tools/qaudio/src/qaudio/covers.py`, `tags.py`, `reading.py`, `rows.py`, `source.py`, `importer.py`, `scan.py`, `data/schema/1.sql`, the Schema and the Rules, `tests/test_covers.py`

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: What was unsorted is filed; every album has its folder; the note for whoever finds `.qaudio`

Files: `scan.py`, `filing.py`, `rows.py`, `vault.py`, `telling.py`, `data/README.txt`, `tests/test_scan.py`

Verify: as T01

- [ ] done

### T03: When and how each song came in; making the database again

Files: `arrivals.py`, `rebuild.py`, `cli.py`, `telling.py`, the Schema and the Rules, `tests/test_rebuild.py`

Verify: as T01

- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
