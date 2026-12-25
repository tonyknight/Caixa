---
id: 20261225-01-qfoto-comes-with-caixa
title: qfoto comes with Caixa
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

Installing Caixa installs qfoto. A box knows its `Photos/` folder and says in its README what it is. Diagnostics and the import know whether exiftool is there.

## Acceptance criteria

- [x] `tools/install.sh` and `pyproject.toml` install qfoto with Caixa, and a test holds them to it.
- [x] A new box's README describes `Photos/`; a box made before gets it with its first photo import.
- [x] `caixa doctor` lists qfoto, and exiftool as what photos need.

## Context

Requirements: D1, R1, R12.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: Installing Caixa installs qfoto

Files: `pyproject.toml`, `tools/install.sh`, `README.md`, `caixa/requirements.py`, `caixa/diagnostics.py`, `caixa/revision.py`, `tests/test_dependencies.py`

qfoto is a dependency by name and comes from `tools/qfoto`, as Chattr does. A Caixa brought up to date without
installing again says which command installs it. `caixa doctor` names it, and what exiftool is for.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_dependencies.py tests/test_diagnostics.py`

- [x] done

### T02: The box says what `Photos/` is

Files: `caixa/box.py`, `caixa/photos/__init__.py`, `tests/test_photos_box.py`

The README of a new box describes the folder. One that Caixa wrote before gets the paragraph when photos first
come in; one a person wrote is never touched.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_photos_box.py tests/test_collector_contract.py`

- [x] done

## Completion report

- **Outcome:** `tools/install.sh`, and the command in the README, install qfoto with Caixa from `tools/qfoto`. A Caixa brought up to date without installing again names the command to run. `caixa doctor` lists qfoto and Chattr with their versions, and says that exiftool is what photos need. A box's README describes `Photos/`; one that Caixa wrote earlier gets the paragraph with its first photos.
- **Files:** `pyproject.toml`, `tools/install.sh`, `README.md`, `caixa/requirements.py`, `caixa/diagnostics.py`, `caixa/revision.py`, `caixa/box.py`, `caixa/photos/__init__.py`; `tests/test_dependencies.py`, `tests/test_diagnostics.py`, `tests/test_photos_box.py`.
- **Errors:** none.
- **Verify:** 24 and 36 passed; mypy: no new errors (41 older ones).

## Review

2026-12-25, in session. **Verdict: clean.** What the import says without exiftool was moved to ticket 02, where the import is.

## Notes

Append-only running log. Each entry dated.
