---
id: 20261224-21-exiftool-goes-on-when-qfoto-is-killed
title: exiftool goes on when qfoto is killed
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

qfoto keeps one exiftool running for each worker. When qfoto itself is killed (`kill`, a crash, a
power manager), those exiftools are not told, and they wait for more work for ever: found on
2026-12-24, when 700 of them, left by the test that kills qfoto at every step, had taken 12 GB of
memory. Nothing a user's library holds is touched by it.

## Acceptance criteria

- [x] Every exiftool ends within seconds of qfoto being killed, whatever killed it.
- [x] An exiftool that is working, or waiting for work while qfoto lives, is not disturbed.
- [x] After the whole test suite no exiftool is left.

## Context

`src/qfoto/exiftool.py` (ticket 04). At the end of its input, exiftool with `-stay_open` waits a
hundredth of a second and reads again, without end. qfoto gives it a configuration file, which is
Perl and can look whether qfoto is still there.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: exiftool looks whether qfoto is still there
Files: `src/qfoto/data/exiftool.config`, `src/qfoto/exiftool.py`, `tests/test_exiftool.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`, then no exiftool is left.
- [x] done

## Completion report

- **Outcome:** each exiftool looks every second whether the qfoto that started it is still there, and ends when it is not.
- **Files:** `src/qfoto/data/exiftool.config`, `tests/test_exiftool.py`.
- **Errors:** the fault itself; it had been slowing this computer while other tickets were built and measured.
- **Verify:** `python -m pytest -q tests`: 422 passed; `python -m mypy`: no issues; no exiftool left afterwards (before: 700 after some hours of work). The new tests failed before the change, for `SIGKILL` and `SIGTERM` both.

## Review

2026-12-24, in session. **Verdict: clean, one minor.**

- *Minor:* on Windows it is written the same way but has not been tried there.

## Notes

Append-only running log. Each entry dated.
