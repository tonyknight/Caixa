---
id: 20261227-03-bringing-a-vault-into-the-box
title: "Bringing a vault into the box"
type: feature
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: [20261227-02-qaudio-brings-a-vault-to-another-place-whole]
subtasks: []
---

## Description

The importer Audio brings a qaudio vault into the box, by its name and its type.

## Acceptance criteria

- [ ] Pointed at a vault, the import screen says its name and its type before anything else, and the name can be changed
- [ ] The preview says how many artists, albums, songs and playlists there are, the first and last year, and the room it takes in GB; without enough room it still says first what it found
- [ ] The vault is in `Audio/<name>/` with everything a person did in it, and the player is at `Audio/index.html`
- [ ] A name that is taken is refused with a plain reason; a vault the box has already gets only its new songs
- [ ] A folder with several vaults in it brings all of them, each by its name and type
- [ ] Stopped or cancelled, the same import goes on from there

## Context

Of the Requirements: D2, D6 to D10, D14, R2 to R5.

## Implementation plan

Status: approved
Current task: T01

### T01: The importer

- [ ] T01
- **Files:** `caixa/collectors/audio.py`, `caixa/collectors/registry.py`, `pyproject.toml`, `caixa/service.py`, `tests/test_audio_import.py`
- **Verify:** `python -m pytest -q tests/test_audio_import.py`

### T02: The screen

- [ ] T02
- **Files:** `caixa/service.py`, `web/src/client/pages/ImportPage.tsx`, `web/src/client/pages/AudioStep.tsx`, `api.ts`, `locales.ts`, `web/tests/import-page.test.tsx`
- **Verify:** `pnpm --dir web exec vitest run tests/import-page.test.tsx`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
