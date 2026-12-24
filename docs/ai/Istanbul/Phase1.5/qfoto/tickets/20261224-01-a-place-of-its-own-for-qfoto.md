---
id: 20261224-01-a-place-of-its-own-for-qfoto
title: A place of its own for qfoto
type: chore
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

`tools/qfoto/` as a package of its own, with the qfoto repository's first commit joined to Caixa's
history, its tests and type checks running, and nothing in it yet but the `qfoto` command's version
and help.

## Acceptance criteria

- [x] `git subtree add` brought in the qfoto repository's commit (README and MIT licence), unchanged, from a clone with its whole history.
- [x] `tools/mirror/mirror-chattr.sh --prefix tools/qfoto --dry-run` against the qfoto repository reports a fast-forward; nothing is pushed.
- [x] `pip install -e tools/qfoto` works in an environment without Caixa and Chattr, and `qfoto --version` and `qfoto --help` answer.
- [x] Its tests run on their own and in Caixa's suite (`testpaths`); mypy is strict and clean.
- [x] `NOTICE` names qfoto, its licence and what it installs.

## Context

D1, D4, R1; `tools/mirror/`, `NOTICE`, `pyproject.toml`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The qfoto repository's history joined to Caixa's
Files: `tools/qfoto/README.md`, `tools/qfoto/LICENSE` (by `git subtree add`, unchanged).
Verify: `git merge-base --is-ancestor fda79ee HEAD && bash tools/mirror/mirror-chattr.sh --remote https://github.com/tonyknight/qfoto --branch main --prefix tools/qfoto --dry-run`
- [x] done

### T02: The package, its command, its tests and types
Files: `tools/qfoto/pyproject.toml`, `tools/qfoto/.gitignore`, `tools/qfoto/src/qfoto/__init__.py`, `cli.py`, `__main__.py`, `py.typed`, `tools/qfoto/tests/test_cli.py`, `tools/qfoto/tests/conftest.py`, `pyproject.toml` (`testpaths`), `NOTICE`, `Development.md`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** `tools/qfoto/` holds the qfoto repository's own first commit (`fda79ee`, README and licence unchanged) with its history joined to Caixa's, and an installable package beside it: the `qfoto` command answers `--version` and `--help`. The mirror's dry run is a fast-forward of the qfoto repository; nothing was pushed there.
- **Files:** `tools/qfoto/pyproject.toml`, `.gitignore`, `src/qfoto/` (`__init__`, `__main__`, `cli`, `py.typed`), `tests/test_cli.py`; `pyproject.toml` (`testpaths`), `NOTICE`, `Development.md`.
- **Errors:** `git subtree add` makes its commit without the repository's hook, and took the container's own identity; corrected before anything was pushed, and the checkout's identity set to the maintainer's.
- **Verify:** `python -m pytest -q tests`: 4 passed; `python -m mypy`: no issues; in Caixa's environment, qfoto's tests with `tests/test_dependencies.py` and `tests/test_mirror.py`: 23 passed; mirror dry run: "would push 1 commit(s)".

## Review

2026-12-24, in session. **Verdict: clean.** The history, the dry run, the separate environment and `NOTICE` were each checked by running them.

## Notes

Append-only running log. Each entry dated.

### 2026-12-24
Work in place, on 2026-Istanbul/Phase1.5-qfoto from working: the container is already a place of its own (worktree: false).
