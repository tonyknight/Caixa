---
id: 20261227-01-qaudio-comes-with-caixa
title: qaudio comes with Caixa
type: feature
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Caixa installs qaudio as it installs qfoto, and knows what `Audio/` in a box is.

## Acceptance criteria

- [x] Installing Caixa installs qaudio, and `caixa doctor` names it and what FFmpeg is for
- [x] The README of a new box says what `Audio/` is; that of an older box is told so with the first audio, unless a person wrote it
- [x] No undo of another import touches `Audio/`, and a reset leaves it
- [x] The vaults' databases, settings and logs are never given out by the box's server

## Context

Of the Requirements: D1, D5, D20, R1, R14. `caixa/photos/__init__.py` is the pattern.

## Implementation plan

Status: done
Current task: 

### T01: The package and the folder

- [x] T01
- **Files:** `caixa/audio/__init__.py`, `caixa/box.py`, `caixa/undo.py`, `caixa/reset.py`, `caixa/requirements.py`, `caixa/diagnostics.py`, `pyproject.toml`, `tools/install.sh`, `caixa/service.py`, `tests/conftest.py`, `tests/test_audio_box.py`
- **Verify:** `python -m pytest -q tests/test_audio_box.py tests/test_photos_box.py tests/test_dependencies.py tests/test_install_script.py`
- [x] done
## Completion report

- **Outcome:** Installing Caixa installs qaudio with it, and `caixa doctor` names it and says what FFmpeg is for. The README of a new box says what `Audio/` is; an older one is told with the first audio (`caixa/readme.py`, shared with photos). Nothing in `Audio/` is swept away by an undo or a reset, and the vaults' databases, settings and logs are given to nobody.
- **Files:** caixa/audio/__init__.py, caixa/readme.py, caixa/box.py, caixa/photos/__init__.py, caixa/undo.py, caixa/requirements.py, caixa/revision.py, caixa/diagnostics.py, caixa/service.py, pyproject.toml, tools/install.sh, README.md, Development.md, tests/conftest.py, tests/test_audio_box.py, tests/test_dependencies.py
- **Errors:** None.
- **Verify:** tests/test_audio_box.py, test_photos_box.py, test_photos_undo.py, test_undo.py, test_reset.py, test_dependencies.py, test_install_script.py passed; mypy shows no new errors.

## Review

2026-12-27: clean. `Photos/` and `Audio/` now share one way to add their paragraph to an older README.

## Notes

Append-only running log. Each entry dated.
