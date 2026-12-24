---
id: 20261224-26-every-core-but-one-is-really-at-work
title: Every core but one is really at work
type: bug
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

The maintainer, 2026-12-24, importing 54,028 real photos on a Mac: "it does not look like we are using max
workers during import. It's getting annoying to see only 22% of the CPU being used while I wait." And of the
line "Ctrl-C stops it after the photos in hand. The same import then goes on from there.": "Bad english and
confusing to say the least."

Found: the workers were threads. Python runs one thread at a time in a process, and some of Pillow's work holds
the others up too: a stand-in for 13 cores reached the limit of one core at about 100 photos a second. Results
were taken in order with little room, so one long video could leave the others waiting. And Ctrl-C reached
exiftool as well: stopping took 19 seconds, and photos that were ready were thrown away.

## Acceptance criteria

- [x] In a long job each worker is a process of its own, for imports, scans, thumbnails and faces.
- [x] Its speed grows with the workers: the stand-in for many cores no longer meets the limit of one core.
- [x] One slow file does not leave the others waiting.
- [x] Ctrl-C stops an import within seconds, and what was ready is kept.
- [x] What is said about stopping is plain English.

## Context

`src/qfoto/parallel.py`, `intake.py`, `scan.py`, `thumbnails.py`, `faces.py`; D23.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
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

- **Outcome:** in a long job each worker is a process of its own, with its own exiftool, for imports, scans, thumbnails and faces. With 13 workers in a stand-in for many cores, the program that saves went from 94% of one core to 7%. A slow file has eight pieces of work for each worker behind it before anyone waits. Ctrl-C stops an import of 12-megapixel photos in 1.7 seconds, not 19, and keeps what was ready. A photo that ends its process fails alone. The messages are in plain English.
- **Files:** `src/qfoto/helper.py` (new), `parallel.py`, `intake.py`, `scan.py`, `thumbnails.py`, `faces.py`, `exiftool.py`, `video.py`, `cli.py`, `interview.py`; `tests/test_workers.py` (new).
- **Errors:** none left. Three tests stopped work that could now be over before they said so; they slow it down first.
- **Verify:** `python -m pytest -q tests`: 606 passed; `python -m mypy`: no issues in 41 files.

## Review

2026-12-24, in session. **Verdict: clean, two minors.**

- *Minor:* measured on four cores, and with a stand-in for more; not on a Mac.
- *Minor:* the first look through a folder, before an import begins, still reads one file at a time.

## Notes

Append-only running log. Each entry dated.
