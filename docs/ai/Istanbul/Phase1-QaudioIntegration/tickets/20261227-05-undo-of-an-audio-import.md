---
id: 20261227-05-undo-of-an-audio-import
title: "Undo of an audio import"
type: feature
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: [20261227-03-bringing-a-vault-into-the-box, 20261227-04-a-plain-folder-of-audio-becomes-a-vault]
subtasks: []
---

## Description

An audio import can be undone, and the box is as it was.

## Acceptance criteria

- [ ] A vault that was copied in, or made from a folder, goes out again, and `Audio/` with the last one
- [ ] An import that added to a vault takes out what it brought, and nothing else
- [ ] An import that moved cannot be undone, and says so before it begins
- [ ] When a person did something in the vault since, the undo says so first
- [ ] A file someone put into the vault by hand is not deleted

## Context

Of the Requirements: D13, R6.

## Implementation plan

Status: approved
Current task: T01

### T01: Undo

- [ ] T01
- **Files:** `caixa/audio/__init__.py`, `caixa/undo.py`, `caixa/service.py`, `tools/qaudio/src/qaudio/whole.py`, `tests/test_audio_undo.py`
- **Verify:** `python -m pytest -q tests/test_audio_undo.py tests/test_undo.py`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
