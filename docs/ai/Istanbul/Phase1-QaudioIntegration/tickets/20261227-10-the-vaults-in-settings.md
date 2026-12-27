---
id: 20261227-10-the-vaults-in-settings
title: The vaults in Settings
type: feature
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on:
- 20261227-07-the-left-bar-the-dashboard-cards-and-the-way-back
subtasks: []
plan_status: done
---
## Description

Settings lists the vaults and looks after them.

## Acceptance criteria

- [x] Settings shows each vault with its name, its type and how much is in it
- [x] Scan and Rebuild the database run as jobs, with progress and cancelling, and the index follows
- [x] The reset says that `Audio/` stays

## Context

Of the Requirements: D22.

## Implementation plan

Status: done
Current task: 

### T01: The jobs

- [x] T01
- **Files:** `caixa/audio/upkeep.py`, `caixa/service.py`, `tests/test_audio_upkeep.py`
- **Verify:** `python -m pytest -q tests/test_audio_upkeep.py`
- [x] done
### T02: The section

- [x] T02
- **Files:** `web/src/client/pages/AudioSection.tsx`, `SettingsPage.tsx`, `api.ts`, `locales.ts`, `web/tests/audio-section.test.tsx`
- **Verify:** `pnpm --dir web exec vitest run tests/audio-section.test.tsx tests/settings-page.test.tsx`
- [x] done
## Completion report

- **Outcome:** Settings lists the vaults: each with its name, its type, what is in it, and how many files were not there at the last scan. Scan and Rebuild the database run as jobs of one vault, with progress and cancelling, and the index follows. A scan also hears how loud each new file is, as an import promises. A vault whose database is broken says so and can be rebuilt; what a person did in it stays.
- **Files:** caixa/audio/upkeep.py, caixa/audio/names.py, caixa/collectors/audio.py, caixa/service.py, web AudioSection.tsx, SettingsPage.tsx, JobsPage.tsx, store.ts, locales.ts, tests/test_audio_upkeep.py, web/tests/audio-section.test.tsx
- **Errors:** None.
- **Verify:** test_audio_upkeep.py (6), test_audio_import.py, test_audio_folder.py and test_photos_upkeep.py: 34 passed; the web tests of the section, the jobs, the store and Settings: 98 passed.

## Review

2026-12-27: clean.

## Notes

Append-only running log. Each entry dated.
