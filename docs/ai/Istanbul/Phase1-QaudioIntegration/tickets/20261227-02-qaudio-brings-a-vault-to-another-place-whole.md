---
id: 20261227-02-qaudio-brings-a-vault-to-another-place-whole
title: qaudio brings a vault to another place whole
type: feature
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Another program can bring a vault into a folder of its own, as it is; and take it out again.

## Acceptance criteria

- [x] `commands.copy_vault` copies a vault whole: audio, playlists, stars, plays, texts, pictures, names and settings. Each file is checked, and nothing is read again
- [x] Moved on the same disk the folder is renamed; to another disk each original goes only once its copy is checked
- [x] Stopped, the same call goes on from there; a dry run says what would come and how much room it takes
- [x] A vault that is used in place is copied without what belongs to the other program, and is never moved
- [x] `commands.library` makes the page above vaults also where there is only one
- [x] All of it is in "Using qaudio from another program"

## Context

Of the Requirements: D1, D7, D9, D13, R3, R5, R13. qfoto's `copying.py` is the pattern (both are MIT and of this project).

## Implementation plan

Status: done
Current task: 

### T01: A vault copied or moved whole

- [x] T01
- **Files:** `tools/qaudio/src/qaudio/whole.py`, `commands.py`, `tests/test_whole.py`
- **Verify:** in `tools/qaudio`: `python -m pytest -q tests/test_whole.py`
- [x] done
### T02: The page above only one vault, and what is promised

- [x] T02
- **Files:** `library.py`, `commands.py`, `docs/Using qaudio from another program.md`, `tests/test_library.py`, `tests/test_commands.py`
- **Verify:** in `tools/qaudio`: `python -m pytest -q tests/test_library.py tests/test_commands.py tests/test_documents.py`
- [x] done
## Completion report

- **Outcome:** `commands.copy_vault` brings a vault into another folder whole: each file is checked, nothing is read or looked up again, and a move on the same disk is a rename. Stopped, also at the very end, the same call goes on. A dry run says how much room it takes and there is, even when there is not enough. `commands.page_above` makes the page above vaults for one too. `about` says a vault's lasting id, its type in words and its years.
- **Files:** tools/qaudio/src/qaudio/whole.py, commands.py, library.py, docs/Using qaudio from another program.md, tests/test_whole.py
- **Errors:** None.
- **Verify:** test_whole.py, test_library.py, test_commands.py, test_documents.py: 43 passed; mypy clean; compiles with Python 3.11.

## Review

2026-12-27: clean. A folder that another program keeps gives only what the vault is made of; its copy keeps the setting `in_place`, so qaudio still files nothing there.

## Notes

Append-only running log. Each entry dated.
