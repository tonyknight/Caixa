---
id: 20261227-06-the-player-in-caixa-s-window
title: The player in Caixa's window
type: feature
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on:
- 20261227-02-qaudio-brings-a-vault-to-another-place-whole
- 20261227-03-bringing-a-vault-into-the-box
subtasks: []
plan_status: done
---
## Description

Caixa's server serves the player, and what a person does in it is kept in the vault.

## Acceptance criteria

- [x] Served by Caixa, the player plays, seeks and searches, for one vault and across several
- [x] Stars, plays, playlists, photos and texts made there are in the vault, and are kept by qaudio's own code
- [x] Read-only, everything is shown and played and nothing is changed
- [x] The player's scripts are let in on its page only; the policy of the box's other pages is the same as before
- [x] A change that does not come from the player's own page is refused

## Context

Of the Requirements: D20, D21, R12.

## Implementation plan

Status: done
Current task: 

### T01: What qaudio promises to a program that serves it

- [x] T01
- **Files:** `tools/qaudio/src/qaudio/serve.py`, `commands.py`, the guide, `tests/test_commands.py`
- **Verify:** in `tools/qaudio`: `python -m pytest -q tests/test_commands.py tests/test_serve.py`
- [x] done
### T02: Served by Caixa

- [x] T02
- **Files:** `caixa/web.py`, `caixa/audio/player.py`, `caixa/service.py`, `tests/test_audio_served.py`
- **Verify:** `python -m pytest -q tests/test_audio_served.py tests/test_photos_served.py`
- [x] done
## Completion report

- **Outcome:** The player is served at the address of the box, for one vault and above several, with the scripts and data of qaudio let in on its page only. Songs play and can be moved through, on every computer with the same type. Stars, plays, playlists, photos, notes and who is meant are kept in the vault by qaudio; Caixa looks at who asks and passes the rest on. Read-only, the player knows it and nothing is changed.
- **Files:** caixa/audio/player.py, caixa/web.py, caixa/service.py, tests/test_audio_served.py; tools/qaudio/src/qaudio/serve.py (Player, Page), commands.py, its guide, tests/test_serve.py
- **Errors:** None left. A sample vault of the tests by hand showed no artists after an import: its database was written directly with other times than its files, so qaudio read the files, which have no tags. Real vaults keep the times of their files, and a test holds that.
- **Verify:** tests/test_audio_served.py (8), test_photos_served.py and the web server tests passed; qaudio test_serve.py passed, types clean. Looked at in a browser through Caixa: a vault of 4,000 songs, its dashboard and its search, without an error in the console.

## Review

2026-12-27: clean. The larger limit of a request is for the address of a vault only.

## Notes

Append-only running log. Each entry dated.
