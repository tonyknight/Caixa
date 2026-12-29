---
id: 20261229-02-made-up-videos
title: Made-up videos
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

A small family of videos for the tests, and a very large library on demand. Every artist and person is invented.

## Acceptance criteria

- [x] Every row of D14 is there, each a few seconds long and made by a script.
- [x] Names in every form of D16 and D19, and names that try to mislead.
- [x] Dates in the name, in the file, in both and in neither; people and keywords in XMP; a Live Photo and its clip; a black beginning; a broken file.
- [x] 50,000 videos in each of two vaults, on demand, which share a few files.

## Context

Requirements: R2.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

Everything the tests look at is made by a script, so that nothing real is ever in the repository.

### T01: The small family

Files: `tools/qvideo/tests/video_family.py`, `tests/conftest.py`, `tests/test_family.py`

Two folders, music videos and home videos, of a second or two each. Beside every file stands what qvideo should make of it: its values, its place in a vault, or why it is left.

Verify: `cd tools/qvideo && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: The very large library

Files: `tools/qvideo/tests/large_library.py`

50,000 videos for each purpose as plain facts: names, artists, days and tags. The database is filled with them in ticket 4.

Verify: `cd tools/qvideo && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

## Completion report

- **Outcome:** 37 made-up videos in two folders, each with what qvideo should make of it beside it: every row of D14, every form of name of D16 and D19 and some that mislead, dates in the name, in the file, in both and in neither, people and keywords in XMP and in a file beside, a photo with its clip, a black beginning, a locked, a broken and a bought one. Made in about three seconds, the same on every run. And 50,000 videos for each purpose as plain facts.
- **Files:** `tools/qvideo/tests/` (`video_family.py`, `large_library.py`, `conftest.py`, `test_family.py`)
- **Errors:** none
- **Verify:** 20 passed; `mypy` no issues

## Review

2026-12-29, in session. **Verdict: clean.** The very large library is written into a database in ticket 4, when there are tables and pages for it.

## Notes

Append-only running log. Each entry dated.
