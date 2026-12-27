---
id: 20261227-04-a-plain-folder-of-audio-becomes-a-vault
title: "A plain folder of audio becomes a vault"
type: feature
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: [20261227-03-bringing-a-vault-into-the-box]
subtasks: []
---

## Description

A folder of music or recordings that is no vault becomes one, or adds to one the box has.

## Acceptance criteria

- [ ] Caixa asks whether it is music or spoken word, and for a new vault's name or one of the box's vaults of that type
- [ ] Files are copied, or moved when asked, filed as qaudio files them, and heard for their loudness, in one job
- [ ] Imported again, only what is new comes in
- [ ] The preview says what will be converted, what is there already, what cannot be read, and that FFmpeg is missing when it is needed

## Context

Of the Requirements: D6, D11, D14, R4, R5, R14.

## Implementation plan

Status: approved
Current task: T01

### T01: Taking a folder in

- [ ] T01
- **Files:** `caixa/collectors/audio.py`, `tests/test_audio_folder.py`
- **Verify:** `python -m pytest -q tests/test_audio_folder.py`

### T02: Asking for type and vault

- [ ] T02
- **Files:** `web/src/client/pages/AudioStep.tsx`, `locales.ts`, `web/tests/import-page.test.tsx`
- **Verify:** `pnpm --dir web exec vitest run tests/import-page.test.tsx`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
