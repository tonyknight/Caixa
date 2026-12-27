---
id: 20261227-08-artists-albums-and-songs-in-the-find-box
title: "Artists, albums and songs in the find box"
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

Whoever types a name on the box's first page finds the artist, the album or the song.

## Acceptance criteria

- [ ] Artists, albums and songs, and shows and episodes, are found from the folder and served, with the vault they are in
- [ ] Each result opens the player where it is
- [ ] The first page does not load more than before; with 100,000 songs a letter's piece is there quickly, and the time to draw is measured
- [ ] No identity, found name or calendar entry comes from audio

## Context

Of the Requirements: D3, D4, D17, R7, R8, R10.

## Implementation plan

Status: approved
Current task: T01

### T01: The rows

- [ ] T01
- **Files:** `caixa/audio/find.py`, `caixa/dashboard.py`, `tools/chattr/src/chattr/find.py`, `tools/chattr/src/chattr/templates/find.js`, `tests/test_audio_find.py`
- **Verify:** `python -m pytest -q tests/test_audio_find.py tools/chattr/tests/test_find.py`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
