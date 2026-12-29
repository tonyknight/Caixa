---
id: 20261229-03-a-scan-files-episodes-under-their-artist-also
title: A scan files episodes under their artist, also those filed before
type: feature
priority: medium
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

What is this ticket and why does it exist?

## Acceptance criteria

- [x] One scan moves the episodes of a spoken word vault that was filed by albums into folders named after their artist.
- [x] An episode whose artist was corrected follows it.
- [x] A folder that a person named otherwise, a file they put there since the last scan, music, and a folder used where it lies stay as they are; so does everything with `file_unsorted: false`.
- [x] The show's picture goes along when all went to one show; what qaudio itself wrote about the old name goes; what else a person put there stays; empty folders go.
- [x] The scan says how many it moved, and a second scan does nothing.

## Context

Since 20261228-02 a show is its artist, and an import makes the folder so. Episodes imported before kept their album's folder. The maintainer asked for this before the project closes (2026-12-29).

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: A scan files episodes under their artist

- Files: `src/qaudio/scan.py`, `tags.py`, `sound.py`, `describe.py`, `naming.py`, `telling.py`, `config.py`, `whole.py`, `remove.py`, `tests/test_scan.py`, README, Rules section 9, Requirements D18
- Verify: `python -m pytest -q tests/test_scan.py tests/test_describe.py tests/test_episodes.py`

- [x] T01
- [x] done

## Completion report

- **Outcome:** One scan of a spoken word vault moves the episodes that lie in the folder of what was their show into that of their artist, and says how many. Folders that a person named otherwise stay.
- **Files:** `scan.py`, `tags.py`, `sound.py`, `describe.py`, `naming.py`, `telling.py`, `config.py`, `whole.py`, `remove.py`, `tests/test_scan.py`, README, Rules section 9, Requirements D18
- **Errors:** None.
- **Verify:** 9 new tests; `pytest` 710 passed; browser 126 passed; `mypy` clean.

## Review

2026-12-29: clean. The removal of empty folders was there twice; it is in `naming.py` now.

## Notes

Append-only running log. Each entry dated.
