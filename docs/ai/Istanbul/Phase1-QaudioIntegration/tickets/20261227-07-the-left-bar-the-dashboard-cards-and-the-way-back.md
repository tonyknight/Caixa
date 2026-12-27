---
id: 20261227-07-the-left-bar-the-dashboard-cards-and-the-way-back
title: "The left bar, the dashboard cards and the way back"
type: feature
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: [20261227-03-bringing-a-vault-into-the-box]
subtasks: []
---

## Description

The box's index leads to each vault, says what is in it, and the player leads back.

## Acceptance criteria

- [ ] The left bar has a group Audio with each vault by its name and how many songs or episodes it has
- [ ] The dashboard has a card for each vault: name, type, how many of what, how long, how much room
- [ ] Audio is not in the box's timeline by month
- [ ] The player shows the box's name and leads to its index, from the folder and served
- [ ] After an import the index is up to date by itself

## Context

Of the Requirements: D15, D16, D18, R9.

## Implementation plan

Status: approved
Current task: T01

### T01: On the box's pages

- [ ] T01
- **Files:** `caixa/audio/pages.py`, `caixa/dashboard.py`, `caixa/social/sidebar.py`, `caixa/service.py`, `tests/test_audio_pages.py`
- **Verify:** `python -m pytest -q tests/test_audio_pages.py tests/test_photos_pages.py`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
