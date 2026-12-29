---
id: 20261229-22-qvideo-comes-with-caixa
title: qvideo comes with Caixa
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

`Video/` in a box, installed and named by `caixa doctor`.

## Acceptance criteria

- [x] Installing Caixa installs qvideo, and `caixa doctor` names it.
- [x] The box's `README.md` says what `Video/` is.
- [x] Reset leaves `Video/` as it is.

## Context

Requirements: D30; R20, R23.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

`Video/` beside `Audio/` (D30, R20, R23). Both are folders of vaults that a tool of its own keeps, and the two tools make nearly the same promises, so what Caixa does with them is written once: `caixa/vaults/` has a class `Vaults`, and `caixa/audio/` and `caixa/video/` say what is different. Each of the next tickets moves its part there (importing and undo in 23, the player in 24, the pages and the find box in 25, Settings in 28); the tests of audio stay as they are and hold it to what it did.

### T01: What audio and video have in common

Files: caixa/vaults/__init__.py (new), caixa/audio/__init__.py, tests/test_audio_box.py

A class `Vaults`: the folder in the box and its vaults, what of them is private, the README's paragraph, the page above, waiting for one that is busy, a vault in which nothing is. Audio is one of it.

Verify: python -m pytest -q tests/test_audio_box.py tests/test_audio_import.py tests/test_audio_undo.py tests/test_photos_box.py

- [x] done

### T02: `Video/`, installed and named

Files: caixa/video/__init__.py (new), caixa/{box,readme,requirements,revision,diagnostics,undo,service,cli,reset}.py, caixa/photos/__init__.py, pyproject.toml, tools/install.sh, README.md, Development.md, tests/conftest.py, tests/test_video_box.py (new), tests/test_dependencies.py, tests/test_install_script.py

Installing Caixa installs qvideo and doctor names it, the box's README says what Video/ is (an older box is told with the first video), no undo and no reset touches it, and what is qvideo's own is given to nobody.

Verify: python -m pytest -q tests/test_video_box.py tests/test_audio_box.py tests/test_photos_box.py tests/test_undo.py tests/test_reset.py tests/test_dependencies.py tests/test_install_script.py

- [x] done

## Completion report

- **Outcome:** Installing Caixa installs qvideo, and `caixa doctor` names it. A box has room for `Video/` beside `Audio/`: its README says what it is (an older box is told with its first video), no undo and no reset touches it, and what is qvideos own (databases, settings, logs, who is who) is served to nobody. What Caixa does with a folder of vaults is written once now, in `caixa/vaults/`: audio is one of it and does what it did, video is the other.
- **Files:** caixa/vaults/__init__.py, caixa/video/__init__.py (new), caixa/audio/{__init__,names,pages}.py, caixa/{box,readme,requirements,revision,diagnostics,undo,service,cli,reset}.py, caixa/photos/__init__.py, pyproject.toml, tools/install.sh, README.md, Development.md, tests/{conftest,test_dependencies,test_video_box}.py
- **Errors:** None.
- **Verify:** test_video_box, test_audio_box, test_photos_box, test_undo, test_reset, test_dependencies, test_install_script: 58 passed; test_audio_import, _undo, _pages, _upkeep, test_photos_upkeep: 39 passed; mypy 41 errors, as before; install.sh --dry-run names qvideo.

## Review

Clean. The next tickets move importing, undo, the player, the pages and Settings into the shared part, one at a time, each held by the tests of audio.

## Notes

Append-only running log. Each entry dated.
