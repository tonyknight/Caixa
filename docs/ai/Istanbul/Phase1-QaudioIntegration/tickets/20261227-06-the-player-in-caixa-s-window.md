---
id: 20261227-06-the-player-in-caixa-s-window
title: "The player in Caixa's window"
type: feature
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: [20261227-02-qaudio-brings-a-vault-to-another-place-whole, 20261227-03-bringing-a-vault-into-the-box]
subtasks: []
---

## Description

Caixa's server serves the player, and what a person does in it is kept in the vault.

## Acceptance criteria

- [ ] Served by Caixa, the player plays, seeks and searches, for one vault and across several
- [ ] Stars, plays, playlists, photos and texts made there are in the vault, and are kept by qaudio's own code
- [ ] Read-only, everything is shown and played and nothing is changed
- [ ] The player's scripts are let in on its page only; the policy of the box's other pages is the same as before
- [ ] A change that does not come from the player's own page is refused

## Context

Of the Requirements: D20, D21, R12.

## Implementation plan

Status: approved
Current task: T01

### T01: What qaudio promises to a program that serves it

- [ ] T01
- **Files:** `tools/qaudio/src/qaudio/serve.py`, `commands.py`, the guide, `tests/test_commands.py`
- **Verify:** in `tools/qaudio`: `python -m pytest -q tests/test_commands.py tests/test_serve.py`

### T02: Served by Caixa

- [ ] T02
- **Files:** `caixa/web.py`, `caixa/audio/__init__.py`, `caixa/service.py`, `tests/test_audio_served.py`
- **Verify:** `python -m pytest -q tests/test_audio_served.py tests/test_photos_served.py`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
