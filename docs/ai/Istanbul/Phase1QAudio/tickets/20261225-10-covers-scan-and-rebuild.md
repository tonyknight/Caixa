---
id: 20261225-10-covers-scan-and-rebuild
title: Covers, scan and rebuild
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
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

- [x] The cover in the file, else beside it; the same picture is kept once.
- [x] Corrected tags, moved and renamed files, new and missing ones are found by a scan; what was unsorted and is no longer is filed.
- [x] A second scan with nothing changed writes nothing.
- [x] After deleting the database, a rebuild gives the same vault.

## Context

Requirements: D18; R7, R8.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

What a picture in a file is, is known when its tags are read: the start of its SHA-256 goes into the recording's row. So only one file of each album is opened again, for the two sizes. A picture beside the songs is remembered with its size and time, so that a scan with nothing new reads none.

What cannot be read from the files again is when a song came in, with which import, and what it was converted from. That goes into `.qaudio/imports.jsonl`, a line for each, from which a rebuild takes it.

### T01: Covers

Files: `tools/qaudio/src/qaudio/covers.py`, `tags.py`, `reading.py`, `rows.py`, `source.py`, `importer.py`, `scan.py`, `data/schema/1.sql`, the Schema and the Rules, `tests/test_covers.py`

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: What was unsorted is filed; every album has its folder; the note for whoever finds `.qaudio`

Files: `scan.py`, `filing.py`, `rows.py`, `vault.py`, `telling.py`, `data/README.txt`, `tests/test_scan.py`

Verify: as T01

- [x] done

### T03: When and how each song came in; making the database again

Files: `arrivals.py`, `rebuild.py`, `cli.py`, `telling.py`, the Schema and the Rules, `tests/test_rebuild.py`

Verify: as T01

- [x] done

## Completion report

- **Outcome:** Every song and album has its cover: from the file, or from the picture beside it, which an import now brings along as `cover.jpg`. Each different picture is kept once in two sizes. A scan files what was in `Unsorted` or `Undated` and says more now, and every album knows its folder. `qaudio rebuild` makes the database again from the files; when each song came in and what it was converted from is kept in the new `imports.jsonl`. A converted song whose tag is corrected no longer forgets what it was made from.
- **Files:** new `covers.py`, `arrivals.py`, `rebuild.py`; changed `scan.py`, `importer.py`, `rows.py`, `filing.py`, `playable.py`, `source.py`, `tags.py`, `cli.py`, `telling.py`, `1.sql` (`cx_picture`, `cover_in_file`), the Schema, the Rules, the note in `.qaudio`.
- **Errors:** None that lasted.
- **Verify:** `python -m pytest -q tests`: 324 passed; `python -m mypy`: no issues in 42 files. With 6,000 songs (17 GB) on four cores: import 57 s, 500 new covers 8 s, a scan with nothing new 0.5 s, a rebuild 31 s.

## Review

2026-12-25. **Verdict: minors only.** Read against D18, R7 and R8 and the Rules, sections 9 and 10. The test compares every table before and after the database was deleted. Minor: the history of scans is not in any file and begins anew with a rebuild; a picture beside the episodes of a show is not brought along yet (ticket 17).

## Notes

Append-only running log. Each entry dated.
