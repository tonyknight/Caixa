---
id: 20261227-09-a-box-with-only-audio
title: "A box with only audio"
type: feature
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: [20261227-07-the-left-bar-the-dashboard-cards-and-the-way-back, 20261227-08-artists-albums-and-songs-in-the-find-box]
subtasks: []
---

## Description

A box in which there is nothing but audio is a whole box.

## Acceptance criteria

- [ ] The index has its left bar, its dashboard and its find box
- [ ] The way in and the way back work
- [ ] Messages imported later find their place beside it

## Context

Of the Requirements: D19.

## Implementation plan

Status: approved
Current task: T01

### T01: Only audio

- [ ] T01
- **Files:** `caixa/service.py`, `caixa/dashboard.py`, `tests/test_audio_only.py`
- **Verify:** `python -m pytest -q tests/test_audio_only.py tests/test_photos_only.py`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
