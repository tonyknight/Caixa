---
id: 20261224-01-a-place-of-its-own-for-qfoto
title: A place of its own for qfoto
type: chore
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

`tools/qfoto/` as a package of its own, with the qfoto repository's first commit joined to Caixa's
history, its tests and type checks running, and nothing in it yet but the `qfoto` command's version
and help.

## Acceptance criteria

- [ ] `git subtree add` brought in the qfoto repository's commit (README and MIT licence), unchanged, from a clone with its whole history.
- [ ] `tools/mirror/mirror-chattr.sh --prefix tools/qfoto --dry-run` against the qfoto repository reports a fast-forward; nothing is pushed.
- [ ] `pip install -e tools/qfoto` works in an environment without Caixa and Chattr, and `qfoto --version` and `qfoto --help` answer.
- [ ] Its tests run on their own and in Caixa's suite (`testpaths`); mypy is strict and clean.
- [ ] `NOTICE` names qfoto, its licence and what it installs.

## Context

D1, D4, R1; `tools/mirror/`, `NOTICE`, `pyproject.toml`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: The qfoto repository's history joined to Caixa's
Files: `tools/qfoto/README.md`, `tools/qfoto/LICENSE` (by `git subtree add`, unchanged).
Verify: `git merge-base --is-ancestor fda79ee HEAD && bash tools/mirror/mirror-chattr.sh --remote https://github.com/tonyknight/qfoto --branch main --prefix tools/qfoto --dry-run`
- [ ] done

### T02: The package, its command, its tests and types
Files: `tools/qfoto/pyproject.toml`, `tools/qfoto/.gitignore`, `tools/qfoto/src/qfoto/__init__.py`, `cli.py`, `__main__.py`, `py.typed`, `tools/qfoto/tests/test_cli.py`, `tools/qfoto/tests/conftest.py`, `pyproject.toml` (`testpaths`), `NOTICE`, `Development.md`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.

### 2026-12-24
Work in place, on 2026-Istanbul/Phase1.5-qfoto from working: the container is already a place of its own (worktree: false).
