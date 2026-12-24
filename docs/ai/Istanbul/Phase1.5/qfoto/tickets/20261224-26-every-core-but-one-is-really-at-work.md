---
id: 20261224-26-every-core-but-one-is-really-at-work
title: Every core but one is really at work
type: bug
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

The maintainer, 2026-12-24, importing 54,028 real photos on a Mac: "it does not look like we are using max
workers during import. It's getting annoying to see only 22% of the CPU being used while I wait." And of the
line "Ctrl-C stops it after the photos in hand. The same import then goes on from there.": "Bad english and
confusing to say the least."

Found: the workers were threads. Python runs one thread at a time in a process, and some of Pillow's work holds
the others up too: a stand-in for 13 cores reached the limit of one core at about 100 photos a second. Results
were taken in order with little room, so one long video could leave the others waiting. And Ctrl-C reached
exiftool as well: stopping took 19 seconds, and photos that were ready were thrown away.

## Acceptance criteria

- [ ] In a long job each worker is a process of its own, for imports, scans, thumbnails and faces.
- [ ] Its speed grows with the workers: the stand-in for many cores no longer meets the limit of one core.
- [ ] One slow file does not leave the others waiting.
- [ ] Ctrl-C stops an import within seconds, and what was ready is kept.
- [ ] What is said about stopping is plain English.

## Context

`src/qfoto/parallel.py`, `intake.py`, `scan.py`, `thumbnails.py`, `faces.py`; D23.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task:

### T01: Workers that are processes
Files: `src/qfoto/parallel.py`, `src/qfoto/helper.py`, `src/qfoto/exiftool.py`, `src/qfoto/video.py`, `src/qfoto/intake.py`, `src/qfoto/scan.py`, `src/qfoto/thumbnails.py`, `src/qfoto/faces.py`, `tests/test_parallel.py`, `tests/test_workers.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: Stopping, and how it is said
Files: `src/qfoto/cli.py`, `src/qfoto/interview.py`, `tests/test_workers.py`, `tests/test_interview.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
