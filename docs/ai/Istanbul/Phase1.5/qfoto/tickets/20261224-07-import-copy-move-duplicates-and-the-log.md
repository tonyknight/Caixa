---
id: 20261224-07-import-copy-move-duplicates-and-the-log
title: 'Import: copy, move, duplicates and the log'
type: feature
priority: medium
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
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

- [x] The small family ends in exactly the folders and names its expected results list.
- [x] After a copy, the source is byte for byte what it was.
- [x] After a move, only what the library holds byte for byte is gone from the source; sidecars go with their photos.
- [x] Importing again adds nothing, also after a photo in the library was edited.
- [x] Stopped at each step in turn and run again, it ends as if it had not been stopped.
- [x] `--dry-run` says what would happen and writes nothing.
- [x] Every file is transferred, skipped with a reason or failed with an error, in the summary and in the CSV log.
- [x] exiftool is started once for each worker, not once for each photo; when it is missing, that is said once, with how to install it.

## Context

R5, D3, D5, D9, D23; Rules sections 3 and 5.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The running exiftool, and the date a photo is filed by
Files: `src/qfoto/exiftool.py`, `src/qfoto/metadata.py` (tags looked up by the Schema's names; the date), `src/qfoto/data/cx_value_sources.json` (the dates), `tests/test_exiftool.py`, `tests/test_metadata.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

### T02: What is in a folder: photos, videos, sidecars, and what is left
Files: `src/qfoto/kinds.py` (a file's type, by its content), `src/qfoto/source.py`, `tests/test_source.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

### T03: Copying in
Files: `src/qfoto/intake.py`, `src/qfoto/rows.py` (the database's rows for a photo), `src/qfoto/log.py`, `src/qfoto/parallel.py`, `tests/test_intake.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

### T04: Moving, being stopped at every step, dry run, and the command
Files: the same, `src/qfoto/cli.py`, `tests/test_cli.py`; the Rules, section 5 (the order of the steps, said more exactly).
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** `qfoto import <folder> --to <Master Folder> [--move] [--dry-run] [--workers N]`. Photos are copied into `.qfoto/incoming/`, checked by their hash and read there by several workers, each with one running exiftool; one thread gives them their names, writes the rows, removes originals in a move, and logs. Run again it adds nothing. A move asks first.
- **Files:** `src/qfoto/exiftool.py`, `metadata.py` (dates), `kinds.py`, `source.py`, `intake.py`, `rows.py`, `log.py`, `parallel.py`, `cli.py`, `library.py`, `data/cx_value_sources.json`; `tests/test_exiftool.py`, `test_metadata.py`, `test_source.py`, `test_intake.py`, `test_cli.py`; the Rules, section 5.
- **Errors:** stopped between a photo's rows and the removal of its original, a move left the sidecar behind: sidecars now go first, and go too when the photo is found to be there already. A photo that says another original than its own hash was taken in twice: photos are now recognized by either.
- **Verify:** `python -m pytest -q tests`: 189 passed; `python -m mypy`: no issues. Stopped by `os._exit` before and after each of nine steps, copying and moving (36 cases), then run again: the same files, rows and source as when not stopped.

## Review

2026-12-24, in session. **Verdict: clean, three minors.**

- *Minor:* the Rules' order of the steps was made more exact: the name needs the date, so the copy is read before it gets its place. The safeguards are the same or stronger. **For the maintainer to know.**
- *Minor:* a photo that was marked missing and is imported again gets its old row back at once, instead of at the next scan.
- *Minor:* HEIC, RAW and TIFF are left and said to need converting until ticket 8.

## Notes

Append-only running log. Each entry dated.
