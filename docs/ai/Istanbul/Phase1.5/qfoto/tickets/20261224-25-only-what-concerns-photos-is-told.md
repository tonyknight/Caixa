---
id: 20261224-25-only-what-concerns-photos-is-told
title: Only what concerns photos is told
type: feature
priority: high
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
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

- [ ] Nothing is said of files that are no photos or videos: not before an import, nor after one, nor by a scan. The log still lists them.
- [ ] What does concern a photo or video is said, each with its reason: one that cannot be opened, one of a kind qfoto does not take in, a RAW whose JPEG is taken in, another program's photo library.

## Context

`src/qfoto/source.py`, `cli.py`, `interview.py`; the Rules, section 5, *What is taken*.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task:

### T01: What is told, and what only the log says
Files: `src/qfoto/source.py`, `src/qfoto/scan.py`, `src/qfoto/cli.py`, `src/qfoto/interview.py`, `tests/test_source.py`, `tests/test_cli.py`, `tests/test_interview.py`; the Rules, section 5.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
