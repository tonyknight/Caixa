---
id: 20261227-07-the-left-bar-the-dashboard-cards-and-the-way-back
title: The left bar, the dashboard cards and the way back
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

The box's index leads to each vault, says what is in it, and the player leads back.

## Acceptance criteria

- [x] The left bar has a group Audio with each vault by its name and how many songs or episodes it has
- [x] The dashboard has a card for each vault: name, type, how many of what, how long, how much room
- [x] Audio is not in the box's timeline by month
- [x] The player shows the box's name and leads to its index, from the folder and served
- [x] After an import the index is up to date by itself

## Context

Of the Requirements: D15, D16, D18, R9.

## Implementation plan

Status: done
Current task: 

### T01: On the box's pages

- [x] T01
- **Files:** `caixa/audio/pages.py`, `caixa/dashboard.py`, `caixa/social/sidebar.py`, `caixa/service.py`, `tests/test_audio_pages.py`
- **Verify:** `python -m pytest -q tests/test_audio_pages.py tests/test_photos_pages.py`
- [x] done
## Completion report

- **Outcome:** The index has a group Audio in its left bar, with each vault and how many songs or episodes it has, and a card for each on the dashboard: its type, what is in it, how long it plays and how much room it takes. None of it is in the timeline. The player shows the name of the box above its own and leads to its index, from the folder and served.
- **Files:** caixa/audio/pages.py, caixa/audio/__init__.py, caixa/audio/player.py, caixa/collectors/audio.py, caixa/collectors/chattr.py, caixa/dashboard.py, caixa/documents/view.py, caixa/service.py, tools/chattr index.html (a colour), tests/test_audio_pages.py; tools/qaudio serve.py, service.js, about.js, its guide, elsewhere.test.mjs
- **Errors:** Two, put right: the way back would have been taken for something a person did in the vault when an import is undone, so the import writes it; and a page that is served left the way back out, as nothing outside its folder is served by qaudio itself, so a program that does serve it now says so (Player(around=True)).
- **Verify:** test_audio_pages.py, test_audio_served.py, test_audio_undo.py, test_audio_import.py, test_audio_folder.py, test_photos_in_the_box.py and test_photos_only.py passed; qaudio test_serve.py and elsewhere.test.mjs passed; types as before. In a browser: from the index to the vault and back.

## Review

2026-12-27: clean. That audio alone makes a whole index came with this, as the index has to follow an import; ticket 9 looks at the rest of such a box.

## Notes

Append-only running log. Each entry dated.
