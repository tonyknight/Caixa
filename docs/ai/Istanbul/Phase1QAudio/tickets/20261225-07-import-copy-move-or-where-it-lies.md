---
id: 20261225-07-import-copy-move-or-where-it-lies
title: 'Import: copy, move, or where it lies'
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-06-what-a-file-is-its-sound-and-its-tags
subtasks: []
---
## Description

Taking folders of audio into a vault, safely.

## Acceptance criteria

- [x] The small family gives exactly the folders, names and rows expected, for music and for spoken word.
- [x] Nothing in the source changes when copying; when moving, an original goes only after its copy was checked and recorded.
- [x] A folder used where it lies has no audio file moved, renamed or changed.
- [x] Stopped at each step and run again, it ends as if it had not been stopped; run twice, it takes in nothing.
- [x] The summary is plain, and does not mention what is not audio.

## Context

Requirements: D10, D11, D14, D16, D17; R5.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

An import first looks and plans, then writes. It reads the tags of every file, judges each album as a whole and gives every file its place; then workers copy and check, and one thread names, records and, in a move, removes.

Two files can only have the same sound when it is as many bytes long. So `cx_recording` gets a column `sound_bytes`, and only files of the same length are read whole before the copying: planning 60 GB takes the time of reading its tags.

### T01: Workers, and the names of files and folders

Files: `tools/qaudio/src/qaudio/parallel.py`, `helper.py`, `naming.py`, `tests/test_naming.py`, `tests/test_parallel.py`

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: Who, which album, and where to

Files: `src/qaudio/everyone.py`, `filing.py`, `tests/test_filing.py`

Verify: as T01

- [x] done

### T03: The rows

Files: `src/qaudio/rows.py`, `src/qaudio/data/schema/1.sql`, the Schema document, `tests/test_rows.py`

Verify: as T01

- [x] done

### T04: Taking in: copy, move, or where it lies; and saying how it went

Files: `src/qaudio/source.py`, `importer.py`, `telling.py`, `cli.py`, `sound.py`, `tests/test_importer.py`, `tests/test_cli.py`

Verify: as T01

- [x] done

## Completion report

- **Outcome:** `qaudio import` copies or moves audio into a vault, or takes a folder in where it lies; `qaudio scan` finds what was changed by hand. Every file is read and placed before anything is written. 6,000 songs (17 GB) came in within a minute on 4 cores.
- **Files:** `parallel.py`, `helper.py`, `naming.py`, `everyone.py`, `filing.py`, `rows.py`, `source.py`, `reading.py`, `importer.py`, `scan.py`, `telling.py`, `cli.py`, `data/schema/1.sql` (`sound_bytes`), the Schema and Rules documents, their tests.
- **Errors:** A recording that was missing and came again was named as if its own old path were taken; an answer to Ctrl-C given in the last moment of the reading was not heeded. Both corrected, with tests.
- **Verify:** `pytest tests` 265 passed; `mypy` without complaint.

## Review

2026-12-25. **Verdict: minors only.** Killed at eight different steps, in copies and moves, and run again, the vault is the same as if nothing had happened. The scan is already most of what ticket 10 needs, as a folder used where it lies is taken in by it. Minor: whoever moves files that differ only in their tags from ones the vault has keeps those originals, as intended, and is told so in the log only.

## Notes

Append-only running log. Each entry dated.
