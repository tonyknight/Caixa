---
id: 20261229-07-reading-a-name
title: Reading a name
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

Artist, title and year, or date, time and tags, from the name of a file.

## Acceptance criteria

- [x] A table of examples gives exactly the artist, guests, title, year and note, or the date, time, tags and title that it says.
- [x] No date, year or number becomes a tag.
- [x] Names are brought together as in qaudio, and the answers in `names.yaml` are followed.
- [x] The order in which a date is looked for is that of D21.

## Context

Requirements: D16 to D21.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

A name is read by one module without a database or a disk, `called.py`; another, `known.py`, puts together what the name, the file and the folder say, in the order of the Rules, and keeps where each value came from and what else was said. Artists are brought together by qaudio's own code.

### T01: What a name says

Files: `tools/qvideo/src/qvideo/called.py`, `tools/qvideo/tests/test_called.py`, `tools/qvideo/tests/video_family.py`

Artist, title, date and notes of entertainment; date, time, tags and title of a home video; what a folder says. Written from a table of examples, with those that mislead.

Verify: `python -m pytest -q tests/test_called.py`

- [x] done

### T02: Who is who

Files: `tools/qvideo/src/qvideo/{names,answers,everyone}.py`, `tools/qvideo/tests/test_names.py`

As in qaudio: spellings that are one, guests, `names.yaml`.

Verify: `python -m pytest -q tests/test_names.py`

- [x] done

### T03: What is known of a video

Files: `tools/qvideo/src/qvideo/known.py`, `tools/qvideo/tests/test_known.py`

The name first, then the file, then the folder; a date in the order of D21; where each value came from, and what was said otherwise. Checked against what the made-up family gives.

Verify: `python -m pytest -q tests/test_known.py`

- [x] done

### T04: The Rules say it

Files: `tools/qvideo/docs/(2026-12-29) qvideo Rules.md`

Sections 4 to 6 say what was decided while writing: numbers in front, a date elsewhere in the name, what phones call their files, folders that say nothing.

Verify: read

- [x] done

## Completion report

- **Outcome:** The name of a file gives its artist, guests, title, year and notes, or its date, time, tags and title. What is known of a video is put together from the name, then what is written in it, then its folder, with where each value came from and what was said otherwise.
- **Files:** `called.py`, `known.py`, `names.py`, `answers.py`, `everyone.py`, their tests, the Rules (sections 4 to 6), the Schema (one line), the made-up family (one file).
- **Errors:** The made-up family said that `[2004] [12] [Ana Cruz] notes.mp4` has no date; by the Requirements (D19) a year in brackets in front is one. The family was corrected.
- **Verify:** 367 tests passed; mypy: no issues in 28 files.

## Review

Clean. A table of 53 names of entertainment and 74 of home videos gives exactly what stands beside each; all 14 cases of where a date comes from follow D21.

## Notes

Append-only running log. Each entry dated.
