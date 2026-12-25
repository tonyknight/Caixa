---
id: 20261225-01-a-place-of-its-own-for-qaudio
title: A place of its own for qaudio
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on: []
subtasks: []
---
## Description

The package in `tools/qaudio/`, what it takes over from qfoto, its tests and types, and its mirror.

## Acceptance criteria

- [x] `tools/qaudio/` installs by itself and `qaudio --version` answers, without Caixa, Chattr or qfoto.
- [x] What is the same as in qfoto but for the tool's name is listed in a test, which fails when only one of the two is changed.
- [x] `NOTICE`, licence and a first README.
- [x] A workflow mirrors it as qfoto's is; a rehearsal against the real, empty repository would push.

## Context

Requirements: D1 to D3, D6; R1.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

What qaudio stands on: a package that installs alone, what it shares with qfoto, and the way to its own repository.

### T01: The package

Files: `tools/qaudio/` (`pyproject.toml`, `LICENSE`, `README.md`, `.gitignore`, `src/qaudio/__init__.py`, `__main__.py`, `cli.py`, `errors.py`, `py.typed`, `tests/test_cli.py`), `pyproject.toml` (`testpaths`), `NOTICE`

`qaudio --version` and `--help`; it imports nothing of Caixa, Chattr or qfoto.

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: What it shares with qfoto

Files: `tools/qaudio/src/qaudio/` (`words.py`, `files.py`, `log.py`, `lock.py`), `tests/test_shared_with_qfoto.py`

Copies that differ only in the tool's name, listed in a test of Caixa's.

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`, then `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_shared_with_qfoto.py`

- [x] done

### T03: The mirror

Files: `.github/workflows/mirror-qaudio.yml`, `tools/mirror/README.md`, `README.md`, `tests/test_mirror.py`

As qfoto's, also from the project's branch while it is built. Without its token it fails on `main` and `working`, and only says so on the project's branch.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_mirror.py`, and a rehearsal against the real repository

- [x] done

## Completion report

- **Outcome:** `tools/qaudio/` is a package that installs by itself: `qaudio --version` and `--help` answer with Caixa, Chattr, qfoto and mutagen out of reach. Four modules are qfoto's but for the name, and a test of Caixa's fails when one is changed without the other; more follow as they are needed. The workflow that mirrors it is there. A rehearsal against the real, empty repository would push.
- **Files:** `tools/qaudio/` (`pyproject.toml`, `README.md`, `LICENSE`, `src/qaudio/`, `tests/`), `pyproject.toml`, `NOTICE`, `.github/workflows/mirror-qaudio.yml`, `tools/mirror/README.md`, `README.md`, `tests/test_mirror.py`, `tests/test_shared_with_qfoto.py`.
- **Errors:** none.
- **Verify:** qaudio's tests 7 passed, `mypy` no issues in 8 files; `tests/test_shared_with_qfoto.py` 4 passed; `tests/test_mirror.py` passed; mirror rehearsal: "would push".

## Review

2026-12-25, in session. **Verdict: minors only.** The files are those of the plan.

Minor: the mirror waits for the token `QAUDIO_MIRROR_TOKEN`. Until then its workflow only says so on the project's branch, and nothing is pushed.

## Notes

Append-only running log. Each entry dated.
