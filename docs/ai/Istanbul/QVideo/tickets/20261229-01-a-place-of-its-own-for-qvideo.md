---
id: 20261229-01-a-place-of-its-own-for-qvideo
title: A place of its own for qvideo
type: feature
priority: high
status: done
created: 2026-12-29
updated: 2026-12-29
closed: 2026-12-29
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

The package in `tools/qvideo/`, what it takes over from qaudio and qfoto, its tests and types, and its mirror.

## Acceptance criteria

- [x] `tools/qvideo/` installs by itself and `qvideo --version` answers, without Caixa, Chattr, qfoto or qaudio.
- [x] What is the same in the three tools but for the name is listed in a test, which fails when only one is changed.
- [x] `NOTICE`, licence and a first README.
- [x] A workflow mirrors it as qaudio's is; without its token it only says so on this branch.

## Context

Requirements: D1 to D5; R1.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

What qvideo stands on: a package that installs alone, what it shares with the other two, and the way to its own repository.

### T01: The package, and what it shares

Files: `tools/qvideo/` (`pyproject.toml`, `LICENSE`, `README.md`, `.gitignore`, `src/qvideo/`: `__init__`, `__main__`, `cli`, `errors`, `words`, `files`, `log`, `lock`, `database`, `parallel`, `helper`, `running`; `tests/`), `pyproject.toml` (`testpaths`), `NOTICE`, `tests/test_shared_with_qfoto.py`

`qvideo --version` and `--help`, with nothing of the others in reach. Copies that differ only in the tool's name are listed in a test of Caixa's.

Verify: `cd tools/qvideo && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`, then `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_shared_with_qfoto.py`

- [x] done

### T02: The mirror

Files: `.github/workflows/mirror-qvideo.yml`, `tools/mirror/README.md`, `README.md`, `tests/test_mirror.py`

As qaudio's, also from the project's branch while it is built.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_mirror.py`

- [x] done

## Completion report

- **Outcome:** `tools/qvideo/` is a package that installs by itself: `qvideo --version` and `--help` answer with Caixa, Chattr, qfoto and qaudio out of reach. Seven modules are qaudio's but for the name, and a test of Caixa's fails when one is changed without the other. The workflow that mirrors it is there and waits for the repository and its token.
- **Files:** `tools/qvideo/`, `pyproject.toml`, `NOTICE`, `README.md`, `.github/workflows/mirror-qvideo.yml`, `tools/mirror/README.md`, `tests/test_mirror.py`, `tests/test_shared_with_qfoto.py`
- **Errors:** none
- **Verify:** qvideo's tests 15 passed, `mypy` no issues in 10 files; `tests/test_shared_with_qfoto.py` and `tests/test_mirror.py` 41 passed

## Review

2026-12-29, in session. **Verdict: minors only.** `database` and `running` come with the tickets that need them (3 and 18). The mirror waits for `QVIDEO_MIRROR_TOKEN`; until then it only says so on this branch.

## Notes

Append-only running log. Each entry dated.
