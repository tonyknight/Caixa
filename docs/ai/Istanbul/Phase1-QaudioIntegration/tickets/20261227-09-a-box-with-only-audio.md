---
id: 20261227-09-a-box-with-only-audio
title: A box with only audio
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
- 20261227-08-artists-albums-and-songs-in-the-find-box
subtasks: []
plan_status: done
---
## Description

A box in which there is nothing but audio is a whole box.

## Acceptance criteria

- [x] The index has its left bar, its dashboard and its find box
- [x] The way in and the way back work
- [x] Messages imported later find their place beside it

## Context

Of the Requirements: D19.

## Implementation plan

Status: done
Current task: 

### T01: Only audio

- [x] T01
- **Files:** `caixa/service.py`, `caixa/dashboard.py`, `tests/test_audio_only.py`
- **Verify:** `python -m pytest -q tests/test_audio_only.py tests/test_photos_only.py`
- [x] done
## Completion report

- **Outcome:** A box with audio and nothing else is a whole box: its index has the left bar, the dashboard and the find box, and is not called empty. The dashboard leaves out what says nothing there: how many years, and the identities. The box page names each vault and what is in it. Messages that come later join it, an undo takes them out again, and a reset keeps the vaults and the way to them.
- **Files:** caixa/audio/upkeep.py, caixa/service.py, caixa/reset.py, caixa/cli.py, tools/chattr pages.py and index.html, web BoxPage.tsx, SettingsPage.tsx, api.ts, locales.ts, tests/test_audio_only.py, web/tests/box-page.test.tsx
- **Errors:** None.
- **Verify:** test_audio_only.py (4), test_photos_only.py, test_audio_pages.py, test_render_pages.py and the reset tests: 73 passed; the web tests of the box page, the photos and Settings passed.

## Review

2026-12-27: clean. The words of a box with only photos stay as they were.

## Notes

Append-only running log. Each entry dated.
