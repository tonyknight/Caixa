---
id: 20261227-10-the-vaults-in-settings
title: "The vaults in Settings"
type: feature
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: [20261227-07-the-left-bar-the-dashboard-cards-and-the-way-back]
subtasks: []
---

## Description

Settings lists the vaults and looks after them.

## Acceptance criteria

- [ ] Settings shows each vault with its name, its type and how much is in it
- [ ] Scan and Rebuild the database run as jobs, with progress and cancelling, and the index follows
- [ ] The reset says that `Audio/` stays

## Context

Of the Requirements: D22.

## Implementation plan

Status: approved
Current task: T01

### T01: The jobs

- [ ] T01
- **Files:** `caixa/audio/upkeep.py`, `caixa/service.py`, `tests/test_audio_upkeep.py`
- **Verify:** `python -m pytest -q tests/test_audio_upkeep.py`

### T02: The section

- [ ] T02
- **Files:** `web/src/client/pages/AudioSection.tsx`, `SettingsPage.tsx`, `api.ts`, `locales.ts`, `web/tests/audio-section.test.tsx`
- **Verify:** `pnpm --dir web exec vitest run tests/audio-section.test.tsx tests/settings-page.test.tsx`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
