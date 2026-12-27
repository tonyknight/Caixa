---
id: 20261227-12-every-mode-end-to-end
title: "Every mode, end to end"
type: chore
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: [20261227-05-undo-of-an-audio-import, 20261227-06-the-player-in-caixa-s-window, 20261227-07-the-left-bar-the-dashboard-cards-and-the-way-back, 20261227-08-artists-albums-and-songs-in-the-find-box, 20261227-09-a-box-with-only-audio, 20261227-10-the-vaults-in-settings, 20261227-11-looking-up-beside-the-other-jobs]
subtasks: []
---

## Description

All of it together, from the folder, served and read-only, at full size.

## Acceptance criteria

- [ ] From the folder with nothing running, served, and read-only: index, player, album, song and back, without a broken link
- [ ] With 100,000 songs in five vaults the index opens as quickly as without them, and drawing what audio adds takes seconds
- [ ] By keyboard, and in light and dark

## Context

Of the Requirements: R9 to R12.

## Implementation plan

Status: approved
Current task: T01

### T01: In a real browser

- [ ] T01
- **Files:** `web/tests/e2e-audio.test.ts`, `tests/test_audio_many.py`
- **Verify:** `pnpm --dir web exec vitest run tests/e2e-audio.test.ts`; `python -m pytest -q tests/test_audio_many.py`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
