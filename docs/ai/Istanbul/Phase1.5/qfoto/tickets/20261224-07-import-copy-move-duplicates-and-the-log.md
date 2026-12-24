---
id: 20261224-07-import-copy-move-duplicates-and-the-log
title: 'Import: copy, move, duplicates and the log'
type: feature
priority: medium
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-06-dates-names-and-collisions
subtasks: []
---
## Description

`qfoto import <folder> --to <Master Folder> [--move] [--dry-run]`: photos taken in on several workers,
safely, and able to be stopped and started again. Reads only the dates here; the rest of the metadata
is ticket 9.

## Acceptance criteria

- [ ] The small family ends in exactly the folders and names its expected results list.
- [ ] After a copy, the source is byte for byte what it was.
- [ ] After a move, only what the library holds byte for byte is gone from the source; sidecars go with their photos.
- [ ] Importing again adds nothing, also after a photo in the library was edited.
- [ ] Stopped at each step in turn and run again, it ends as if it had not been stopped.
- [ ] `--dry-run` says what would happen and writes nothing.
- [ ] Every file is transferred, skipped with a reason or failed with an error, in the summary and in the CSV log.
- [ ] exiftool is started once for each worker, not once for each photo; when it is missing, that is said once, with how to install it.

## Context

R5, D3, D5, D9, D23; Rules sections 3 and 5.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: The running exiftool, and the date a photo is filed by
Files: `src/qfoto/exiftool.py`, `src/qfoto/metadata.py` (tags looked up by the Schema's names; the date), `src/qfoto/data/cx_value_sources.json` (the dates), `tests/test_exiftool.py`, `tests/test_metadata.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [ ] done

### T02: What is in a folder: photos, videos, sidecars, and what is left
Files: `src/qfoto/kinds.py` (a file's type, by its content), `src/qfoto/source.py`, `tests/test_source.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [ ] done

### T03: Copying in
Files: `src/qfoto/intake.py`, `src/qfoto/rows.py` (the database's rows for a photo), `src/qfoto/log.py`, `src/qfoto/parallel.py`, `tests/test_intake.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [ ] done

### T04: Moving, being stopped at every step, dry run, and the command
Files: the same, `src/qfoto/cli.py`, `tests/test_cli.py`; the Rules, section 5 (the order of the steps, said more exactly).
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
