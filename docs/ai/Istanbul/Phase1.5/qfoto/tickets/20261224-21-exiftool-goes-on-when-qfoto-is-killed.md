---
id: 20261224-21-exiftool-goes-on-when-qfoto-is-killed
title: exiftool goes on when qfoto is killed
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

qfoto keeps one exiftool running for each worker. When qfoto itself is killed (`kill`, a crash, a
power manager), those exiftools are not told, and they wait for more work for ever: found on
2026-12-24, when 700 of them, left by the test that kills qfoto at every step, had taken 12 GB of
memory. Nothing a user's library holds is touched by it.

## Acceptance criteria

- [ ] Every exiftool ends within seconds of qfoto being killed, whatever killed it.
- [ ] An exiftool that is working, or waiting for work while qfoto lives, is not disturbed.
- [ ] After the whole test suite no exiftool is left.

## Context

`src/qfoto/exiftool.py` (ticket 04). At the end of its input, exiftool with `-stay_open` waits a
hundredth of a second and reads again, without end. qfoto gives it a configuration file, which is
Perl and can look whether qfoto is still there.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task:

### T01: exiftool looks whether qfoto is still there
Files: `src/qfoto/data/exiftool.config`, `src/qfoto/exiftool.py`, `tests/test_exiftool.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`, then no exiftool is left.
- [x] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
