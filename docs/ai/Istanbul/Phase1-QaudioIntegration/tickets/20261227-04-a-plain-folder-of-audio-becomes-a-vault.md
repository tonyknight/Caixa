---
id: 20261227-04-a-plain-folder-of-audio-becomes-a-vault
title: A plain folder of audio becomes a vault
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
subtasks: []
plan_status: done
---
## Description

A folder of music or recordings that is no vault becomes one, or adds to one the box has.

## Acceptance criteria

- [x] Caixa asks whether it is music or spoken word, and for a new vault's name or one of the box's vaults of that type
- [x] Files are copied, or moved when asked, filed as qaudio files them, and heard for their loudness, in one job
- [x] Imported again, only what is new comes in
- [x] The preview says what will be converted, what is there already, what cannot be read, and that FFmpeg is missing when it is needed

## Context

Of the Requirements: D6, D11, D14, R4, R5, R14.

## Implementation plan

Status: done
Current task: 

### T01: Taking a folder in

- [x] T01
- **Files:** `caixa/collectors/audio.py`, `tests/test_audio_folder.py`
- **Verify:** `python -m pytest -q tests/test_audio_folder.py`
- [x] done
### T02: Asking for type and vault

- [x] T02
- **Files:** `web/tests/import-page.test.tsx` (the form asks what the importer gives it, since ticket 3: no page of its own was needed)
- **Verify:** `pnpm --dir web exec vitest run tests/import-page.test.tsx`
- [x] done
## Completion report

- **Outcome:** Pointed at a folder that is no vault, the import asks whether it is music or spoken word, and into a new vault of which name or into one that the box has; nothing is guessed. In one job the files are copied, or moved when asked, filed as qaudio files them, and heard for their loudness. The preview says whose they are, their albums and years, how much room they take, what would be converted, what is there already, what has no tags, what cannot be read, and that FFmpeg is missing when it is needed. Once more, only what is new comes in, and the vault it went into is offered first.
- **Files:** caixa/collectors/audio.py, caixa/audio/__init__.py, caixa/audio/names.py, tests/test_audio_folder.py, web/tests/import-page.test.tsx; tools/qaudio/src/qaudio/importer.py (a dry run says whose each file is), loudness.py (how many wait for FFmpeg), its guide and tests
- **Errors:** None left. While building: a folder without any audio left an empty Audio folder, and without FFmpeg nothing said that the loudness was not heard; both have a test.
- **Verify:** tests/test_audio_folder.py (9), test_audio_import.py and test_audio_box.py: 25 passed. qaudio: loudness, commands and documents 31 passed, importer passed, types clean. Import page tests 64 passed.

## Review

2026-12-27: clean. A vault that another program keeps in its own order is shown, but cannot be chosen, with the reason.

## Notes

Append-only running log. Each entry dated.
