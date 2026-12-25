---
id: 20261225-01-qfoto-comes-with-caixa
title: qfoto comes with Caixa
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on: []
subtasks: []
---
## Description

Installing Caixa installs qfoto. A box knows its `Photos/` folder and says in its README what it is. Diagnostics and the import know whether exiftool is there.

## Acceptance criteria

- [ ] `tools/install.sh` and `pyproject.toml` install qfoto with Caixa, and a test holds them to it.
- [ ] A new box's README describes `Photos/`; a box made before gets it with its first photo import.
- [ ] Without exiftool the photo import says how to get it, before anything begins; diagnostics list it for photos.

## Context

Requirements: D1, R1, R12.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
