---
id: 20261224-25-only-what-concerns-photos-is-told
title: Only what concerns photos is told
type: feature
priority: high
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
notes: ''
parent:
depends_on: []
subtasks: []
---
## Description

The maintainer, 2026-12-24, at the first import of real photos: "573 others left where they are" reads as if
photos were left behind, when it is mostly files that are no photos. "We do not need to tell people we are not
taking non-photo items. This leads to confusion."

## Acceptance criteria

- [x] Nothing is said of files that are no photos or videos: not before an import, nor after one, nor by a scan. The log still lists them.
- [x] What does concern a photo or video is said, each with its reason: one that cannot be opened, one of a kind qfoto does not take in, a RAW whose JPEG is taken in, another program's photo library.

## Context

`src/qfoto/source.py`, `cli.py`, `interview.py`; the Rules, section 5, *What is taken*.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: What is told, and what only the log says
Files: `src/qfoto/source.py`, `src/qfoto/scan.py`, `src/qfoto/cli.py`, `src/qfoto/interview.py`, `tests/test_source.py`, `tests/test_cli.py`, `tests/test_interview.py`; the Rules, section 5.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** nothing is said any more of files that are no photos or videos, before an import, after one, or by a scan; the log still lists them. What concerns photos is said with its reason: a photo or video qfoto cannot take in, a RAW whose JPEG is taken in, another program's photo library, a file that cannot be opened.
- **Files:** `src/qfoto/source.py`, `scan.py`, `cli.py`, `interview.py`; `tests/test_source.py`, `test_cli.py`, `test_interview.py`; the Rules, section 5.
- **Errors:** none.
- **Verify:** `python -m pytest -q tests`: 595 passed; `python -m mypy`: no issues in 40 files.

## Review

2026-12-24, in session. **Verdict: clean, one minor.**

- *Minor:* a picture qfoto does not know, by its content or by its name, counts as no photo. The log has it.

## Notes

Append-only running log. Each entry dated.
