---
id: 20261227-08-artists-albums-and-songs-in-the-find-box
title: Artists, albums and songs in the find box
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

Whoever types a name on the box's first page finds the artist, the album or the song.

## Acceptance criteria

- [x] Artists, albums and songs, and shows and episodes, are found from the folder and served, with the vault they are in
- [x] Each result opens the player where it is
- [x] The first page does not load more than before; with 100,000 songs a letter's piece is there quickly, and the time to draw is measured
- [x] No identity, found name or calendar entry comes from audio

## Context

Of the Requirements: D3, D4, D17, R7, R8, R10.

## Implementation plan

Status: done
Current task: 

### T01: The rows

- [x] T01
- **Files:** `caixa/audio/find.py`, `caixa/dashboard.py`, `tools/chattr/src/chattr/find.py`, `tools/chattr/src/chattr/templates/find.js`, `tests/test_audio_find.py`
- **Verify:** `python -m pytest -q tests/test_audio_find.py tools/chattr/tests/test_find.py`
- [x] done
## Completion report

- **Outcome:** The find box finds artists, albums and songs, and shows and episodes, from the folder and served. A result says whose it is, the year, and the vault, and opens the player there. What is called just what was typed comes first. It loads the pieces of the letters of the words that are typed, and nothing before.
- **Files:** caixa/audio/find.py, caixa/dashboard.py, tools/chattr find.py, find.js, datapieces.py, tests/test_audio_find.py, tools/chattr/tests/test_find.py, web/tests/box-scripts.test.ts, web/tests/e2e-find.test.ts; tools/qaudio commands.py (albums), its guide, tests/test_commands.py
- **Errors:** The guide of qaudio did not list two of its calls (Player, media_type), which its own test said: put right.
- **Verify:** test_audio_find.py (3), test_social_find.py, the tests of all that writes pieces (137) and box-scripts.test.ts passed; qaudio test_commands.py passed. With 100,000 songs of 7,500 names on 11,437 albums: 1.7 s to read and 1.0 s to write (2.2 before each row was turned into text once), 49 MB in all, the largest letter 5.8 MB in 3 pieces. Looked at in a browser from the folder.

## Review

2026-12-27: clean. A test holds that the box database gets nothing but the record of the import.

## Notes

Append-only running log. Each entry dated.
