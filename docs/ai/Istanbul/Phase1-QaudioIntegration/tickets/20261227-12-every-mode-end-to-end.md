---
id: 20261227-12-every-mode-end-to-end
title: Every mode, end to end
type: chore
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on:
- 20261227-05-undo-of-an-audio-import
- 20261227-06-the-player-in-caixa-s-window
- 20261227-07-the-left-bar-the-dashboard-cards-and-the-way-back
- 20261227-08-artists-albums-and-songs-in-the-find-box
- 20261227-09-a-box-with-only-audio
- 20261227-10-the-vaults-in-settings
- 20261227-11-looking-up-beside-the-other-jobs
subtasks: []
plan_status: done
---
## Description

All of it together, from the folder, served and read-only, at full size.

## Acceptance criteria

- [x] From the folder with nothing running, served, and read-only: index, player, album, song and back, without a broken link
- [x] With 100,000 songs in five vaults the index opens as quickly as without them, and drawing what audio adds takes seconds
- [x] By keyboard, and in light and dark

## Context

Of the Requirements: R9 to R12.

## Implementation plan

Status: done
Current task: 

### T01: In a real browser

- [x] T01
- **Files:** `web/tests/e2e-audio.test.ts`, `tests/test_audio_many.py`
- **Verify:** `pnpm --dir web exec vitest run tests/e2e-audio.test.ts`; `python -m pytest -q tests/test_audio_many.py`
- [x] done
## Completion report

- **Outcome:** The whole way works by keyboard alone, from the box to an artist, an album and a song that plays, and back: from the folder with nothing running, served and read-only, in light and dark, wide and narrow. Every result of the find box about audio leads to its own. With 100,000 songs in five vaults the index opens in 30 ms, as a small box does; its first drawing takes 5 s and the next 3 s.
- **Files:** web/tests/e2e-audio.test.ts, web/tests/e2e-support.ts, tests/test_audio_many.py, web/src/client/pages/AudioSection.tsx
- **Errors:** The buttons in Settings showed the name of the vault twice over: now it is only read aloud.
- **Verify:** e2e-audio.test.ts: 10 passed, and the browser refused nothing. test_audio_many.py (slow, run by itself): the way back and the page above 9 s for five vaults at once, first drawing 5.3 s, again 3.2 s, what the audio says 1.6 s, the index 165 kB. The first results of a search come after 0.3 s.

## Review

2026-12-27: clean.

## Notes

Append-only running log. Each entry dated.
