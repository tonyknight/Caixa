---
id: 20261224-23-long-jobs-use-every-core-but-one
title: Long jobs use every core but one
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

The maintainer, 2026-12-24: "Max cores minus one should be our rule for everything that requires long and
splittable tasks." The sooner a job is done, the sooner the computer is free again, and nobody should have to
count their cores. qfoto stopped at 8 workers, whatever the computer had; Caixa's Workers setting began at all
the cores, 12 at most.

## Acceptance criteria

- [ ] Unless told otherwise, qfoto's import, scan and rebuild use one worker for each core but one, with no upper limit, and at least one.
- [ ] Caixa's Workers setting begins at the same number, and can be set to all the cores of any computer.
- [ ] The rule is in `AGENTS.md`, for every contributor.

## Context

`src/qfoto/parallel.py`; Caixa's `caixa/settings.py`. Chattr keeps a number of its own (4) in each user's
settings files, so it needs a ticket of its own.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: Every core but one
Files: `src/qfoto/parallel.py`, `src/qfoto/cli.py`, `tests/test_parallel.py`, `tests/big_library.py`, `docs/Using qfoto from another program.md`; the Requirements (D23).
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: Caixa's Workers setting, and the rule
Files: Caixa's `caixa/settings.py`, `caixa/collectors/pdfImport.py`, `caixa/collectors/social.py`, `tests/test_mail_service.py`, `AGENTS.md`.
Verify: Caixa's tests of the setting and of what reads it.
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
