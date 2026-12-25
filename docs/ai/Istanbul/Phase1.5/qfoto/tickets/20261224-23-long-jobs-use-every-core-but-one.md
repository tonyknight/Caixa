---
id: 20261224-23-long-jobs-use-every-core-but-one
title: Long jobs use every core but one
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

The maintainer, 2026-12-24: "Max cores minus one should be our rule for everything that requires long and
splittable tasks." The sooner a job is done, the sooner the computer is free again, and nobody should have to
count their cores. qfoto stopped at 8 workers, whatever the computer had; Caixa's Workers setting began at all
the cores, 12 at most.

## Acceptance criteria

- [x] Unless told otherwise, qfoto's import, scan and rebuild use one worker for each core but one, with no upper limit, and at least one.
- [x] Caixa's Workers setting begins at the same number, and can be set to all the cores of any computer.
- [x] The rule is in `AGENTS.md`, for every contributor.

## Context

`src/qfoto/parallel.py`; Caixa's `caixa/settings.py`. Chattr keeps a number of its own (4) in each user's
settings files, so it needs a ticket of its own.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: Every core but one
Files: `src/qfoto/parallel.py`, `src/qfoto/cli.py`, `tests/test_parallel.py`, `tests/big_library.py`, `docs/Using qfoto from another program.md`; the Requirements (D23).
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: Caixa's Workers setting, and the rule
Files: Caixa's `caixa/settings.py`, `caixa/collectors/pdfImport.py`, `caixa/collectors/social.py`, `tests/test_mail_service.py`, `AGENTS.md`.
Verify: Caixa's tests of the setting and of what reads it.
- [x] done

## Completion report

- **Outcome:** qfoto's import, scan and rebuild use one worker for each processor core but one, with no upper limit and at least one, unless `--workers` says otherwise; `--help` says how many that is on this computer. Caixa's Workers setting begins at the same number and can be set to all the cores. The rule is in `AGENTS.md`.
- **Files:** qfoto's `parallel.py`, `cli.py`, `tests/test_parallel.py`, `tests/big_library.py`; Caixa's `parallel.py`, `settings.py`, `collectors/pdfImport.py`, `collectors/social.py`, `tests/test_mail_service.py`; `AGENTS.md`; the Requirements, D23.
- **Errors:** none.
- **Verify:** qfoto: 569 passed, mypy clean. Caixa, the 62 test files that touch workers or settings: 942 passed, 3 failed, the same that fail on `working` without this branch. An import of 240 photos of 12 megapixels on 4 cores: 40 s with one worker, 21 with two, 15 with the usual three.

## Review

2026-12-24, in session. **Verdict: clean, two minors.**

- *Minor:* a box whose Workers setting was saved before keeps its number.
- *Minor:* Chattr still begins at 4, a number kept in each user's own settings files. It needs a ticket of its own.

## Notes

Append-only running log. Each entry dated.
