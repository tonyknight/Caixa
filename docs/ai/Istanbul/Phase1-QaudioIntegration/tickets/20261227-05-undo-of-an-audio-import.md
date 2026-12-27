---
id: 20261227-05-undo-of-an-audio-import
title: Undo of an audio import
type: feature
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on:
- 20261227-03-bringing-a-vault-into-the-box
- 20261227-04-a-plain-folder-of-audio-becomes-a-vault
subtasks: []
plan_status: done
---
## Description

An audio import can be undone, and the box is as it was.

## Acceptance criteria

- [x] A vault that was copied in, or made from a folder, goes out again, and `Audio/` with the last one
- [x] An import that added to a vault takes out what it brought, and nothing else
- [x] An import that moved cannot be undone, and says so before it begins
- [x] When a person did something in the vault since, the undo says so first
- [x] A file someone put into the vault by hand is not deleted

## Context

Of the Requirements: D13, R6.

## Implementation plan

Status: done
Current task: 

### T01: Undo

- [x] T01
- **Files:** `caixa/audio/undo.py`, `caixa/undo.py`, `caixa/service.py`, `tools/qaudio/src/qaudio/remove.py`, `tests/test_audio_undo.py`
- **Verify:** `python -m pytest -q tests/test_audio_undo.py tests/test_undo.py`
- [x] done
## Completion report

- **Outcome:** An audio import can be undone, and the box is as it was. A vault that came goes again, found by its number also when its folder was renamed, and Audio/ goes with the last one; what a stopped copy left goes too. From a vault that was there before, only what the import added goes. A file that somebody put there by hand stays, and so does a picture of their own. What a person did in the vault since (listened, stars, playlists, who is who, notes) is said before the undo begins. A move is refused, with the reason.
- **Files:** caixa/audio/undo.py, caixa/audio/__init__.py, caixa/undo.py, caixa/service.py, caixa/cli.py, tests/test_audio_undo.py; web/src/client/pages/JobsPage.tsx, api.ts, locales.ts, web/tests/jobs-page.test.tsx, caixa/data/web; tools/qaudio/src/qaudio/remove.py, commands.py, its guide, tests/test_remove.py
- **Errors:** None left.
- **Verify:** tests/test_audio_undo.py (6), test_undo.py, test_photos_undo.py and the audio import tests: 53 passed. qaudio: 33 passed, types clean. Jobs page: 33 passed.

## Review

2026-12-27: clean. The new promise of qaudio deletes files for good, so it takes the list of what came and never guesses; the guide says so, and no command of qaudio offers it.

## Notes

Append-only running log. Each entry dated.
