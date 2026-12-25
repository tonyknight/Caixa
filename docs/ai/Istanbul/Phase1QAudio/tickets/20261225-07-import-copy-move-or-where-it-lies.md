---
id: 20261225-07-import-copy-move-or-where-it-lies
title: 'Import: copy, move, or where it lies'
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-06-what-a-file-is-its-sound-and-its-tags
subtasks: []
---
## Description

Taking folders of audio into a vault, safely.

## Acceptance criteria

- [ ] The small family gives exactly the folders, names and rows expected, for music and for spoken word.
- [ ] Nothing in the source changes when copying; when moving, an original goes only after its copy was checked and recorded.
- [ ] A folder used where it lies has no audio file moved, renamed or changed.
- [ ] Stopped at each step and run again, it ends as if it had not been stopped; run twice, it takes in nothing.
- [ ] The summary is plain, and does not mention what is not audio.

## Context

Requirements: D10, D11, D14, D16, D17; R5.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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

- [ ] done

### T04: Taking in: copy, move, or where it lies; and saying how it went

Files: `src/qaudio/source.py`, `importer.py`, `telling.py`, `cli.py`, `sound.py`, `tests/test_importer.py`, `tests/test_cli.py`

Verify: as T01

- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
