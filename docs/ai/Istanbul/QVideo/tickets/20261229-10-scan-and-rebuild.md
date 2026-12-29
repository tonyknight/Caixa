---
id: 20261229-10-scan-and-rebuild
title: Scan and rebuild
type: feature
priority: high
status: done
created: 2026-12-29
updated: 2026-12-29
closed: 2026-12-29
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Keeping the vault in step with its files, and making the database again from them.

## Acceptance criteria

- [x] A file that was renamed, moved, added or taken away is found, and keeps its stars, plays and playlists.
- [x] What waits in `Unsorted/` or `Undated/` is filed once its name says enough; nothing else is moved.
- [x] A second scan writes nothing.
- [x] After deleting the database, `rebuild` brings everything back.

## Context

Requirements: D25; R7.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

As in qaudio, with four differences. A video is large: one that was renamed or moved keeps its size and its time, and is known by them without being read whole. What lies beside it moves with it. The folder in which its owner has put a file counts, but not the one in which qvideo filed it. And what was looked at and left, such as the clips of Live Photos, is kept in a table, so that the next scan does not open it again.

### T01: What the owner says of names

Files: `tools/qvideo/src/qvideo/follow.py`

names.yaml is followed: the videos of those whom a change concerns are read again.

Verify: `python -m pytest -q tests/test_scan.py`

- [x] done

### T02: The scan

Files: `tools/qvideo/src/qvideo/{scan,reading,filing,arrivals}.py`, `data/schema/1.sql`

New, changed, moved, missing, there again, filed; a folder used where it lies.

Verify: `python -m pytest -q tests/test_scan.py`

- [x] done

### T03: Rebuild

Files: `tools/qvideo/src/qvideo/{rebuild,listening}.py`

From the files, imports.jsonl, the answers, listening.json and plays; pictures and loudness stay.

Verify: `python -m pytest -q tests/test_rebuild.py`

- [x] done

### T04: The command

Files: `tools/qvideo/src/qvideo/{telling,cli}.py`

`import --in-place`, `scan`, `rebuild`.

Verify: `python -m pytest -q tests/test_cli.py`

- [x] done

## Completion report

- **Outcome:** `qvideo scan` finds what is new, changed, renamed, moved, gone or there again, and files what waited in Unsorted or Undated once its name says enough. `qvideo import FOLDER --in-place` uses a folder where it lies. `qvideo rebuild` makes the database again from the files and what is written beside them. names.yaml is followed by an import and a scan.
- **Files:** src/qvideo/{scan,follow,rebuild,listening}.py new; reading, filing, importer, naming, telling, cli; table cx_left; tests/test_scan.py, tests/test_rebuild.py; Rules section 12, Schema
- **Errors:** A file that could not be read and is whole again kept its error, because its contents were the same as before: it is read again now.
- **Verify:** python -m pytest -q tests: 426 passed; python -m mypy: no issues in 44 files. A second scan leaves every row, file and page as it was; after deleting the database a rebuild gives the same rows, for both kinds of vault.

## Review

2026-12-29: clean. Each acceptance criterion has its own test. Playlists come in ticket 13; they are kept by the same fingerprint as stars and plays.

## Notes

Append-only running log. Each entry dated.
