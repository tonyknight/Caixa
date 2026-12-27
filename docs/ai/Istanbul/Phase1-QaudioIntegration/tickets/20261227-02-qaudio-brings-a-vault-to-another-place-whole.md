---
id: 20261227-02-qaudio-brings-a-vault-to-another-place-whole
title: "qaudio brings a vault to another place whole"
type: feature
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

Another program can bring a vault into a folder of its own, as it is; and take it out again.

## Acceptance criteria

- [ ] `commands.copy_vault` copies a vault whole: audio, playlists, stars, plays, texts, pictures, names and settings. Each file is checked, and nothing is read again
- [ ] Moved on the same disk the folder is renamed; to another disk each original goes only once its copy is checked
- [ ] Stopped, the same call goes on from there; a dry run says what would come and how much room it takes
- [ ] A vault that is used in place is copied without what belongs to the other program, and is never moved
- [ ] `commands.library` makes the page above vaults also where there is only one
- [ ] All of it is in "Using qaudio from another program"

## Context

Of the Requirements: D1, D7, D9, D13, R3, R5, R13. qfoto's `copying.py` is the pattern (both are MIT and of this project).

## Implementation plan

Status: approved
Current task: T01

### T01: A vault copied or moved whole

- [ ] T01
- **Files:** `tools/qaudio/src/qaudio/whole.py`, `commands.py`, `tests/test_whole.py`
- **Verify:** in `tools/qaudio`: `python -m pytest -q tests/test_whole.py`

### T02: The page above only one vault, and what is promised

- [ ] T02
- **Files:** `library.py`, `commands.py`, `docs/Using qaudio from another program.md`, `tests/test_library.py`, `tests/test_commands.py`
- **Verify:** in `tools/qaudio`: `python -m pytest -q tests/test_library.py tests/test_commands.py tests/test_documents.py`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
