---
id: 20261227-01-qaudio-comes-with-caixa
title: "qaudio comes with Caixa"
type: feature
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

Caixa installs qaudio as it installs qfoto, and knows what `Audio/` in a box is.

## Acceptance criteria

- [ ] Installing Caixa installs qaudio, and `caixa doctor` names it and what FFmpeg is for
- [ ] The README of a new box says what `Audio/` is; that of an older box is told so with the first audio, unless a person wrote it
- [ ] No undo of another import touches `Audio/`, and a reset leaves it
- [ ] The vaults' databases, settings and logs are never given out by the box's server

## Context

Of the Requirements: D1, D5, D20, R1, R14. `caixa/photos/__init__.py` is the pattern.

## Implementation plan

Status: approved
Current task: T01

### T01: The package and the folder

- [ ] T01
- **Files:** `caixa/audio/__init__.py`, `caixa/box.py`, `caixa/undo.py`, `caixa/reset.py`, `caixa/requirements.py`, `caixa/diagnostics.py`, `pyproject.toml`, `tools/install.sh`, `caixa/service.py`, `tests/conftest.py`, `tests/test_audio_box.py`
- **Verify:** `python -m pytest -q tests/test_audio_box.py tests/test_photos_box.py tests/test_requirements.py`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
