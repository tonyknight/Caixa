---
id: 20261230-07-undo-reset-and-drawing-again
title: Undo, reset and drawing again
type: feature
priority: high
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-06-import-from-a-folder
subtasks: []
plan_status: done
---
## Description

**Undo, reset, and drawing again** (R9; D39).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] Undoing a first import takes out all of it, the folder Obsidian too. Undoing a later one puts back what it replaced, moved or marked, byte for byte, and the database and the reader with it.
- [x] What somebody changed or added in the box since then is not lost by an undo, not of this import nor of any other.
- [x] A reset takes the vaults out. Files that somebody else put there, or changed, stay and are named.
- [x] The reader can be drawn again from the box alone, without the vault, and is then the same as before.

## Implementation plan

Status: done
Current task: 

Before an import, all files of the vaults are kept in the import's snapshot as further names of the same files (hard links), which takes no room; Caixa never writes into a file that is there, it puts another in its place. Where a disk has no such links, they are copied.

### T01: Undo

Files: caixa/obsidian/undo.py, caixa/undo.py, caixa/service.py; tests/test_obsidian_undo.py

Keeping, putting back; the vaults are no longer among the files that other undos look after.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_undo.py tests/test_undo.py

- [x] done

### T02: Reset

Files: caixa/reset.py, caixa/obsidian/undo.py; tests/test_obsidian_undo.py

What Caixa wrote goes, the rest is named.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_undo.py tests/test_reset.py

- [x] done

### T03: Drawing again

Files: caixa/obsidian/importing.py, caixa/service.py; tests/test_obsidian_undo.py

From the box alone, as a job.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_undo.py; python -m mypy --python-version 3.12 caixa

- [x] done

## Completion report

- **Outcome:** An import of a vault can be undone, the first one and later ones, and a reset takes the vaults out. What somebody did in the box by hand is lost by neither. The reader can be drawn again from the box alone (`obsidian.draw`, a job).
- **Files:** caixa/obsidian/undo.py, importing.py, files.py, caixa/undo.py, caixa/reset.py, caixa/service.py, tests/test_obsidian_undo.py
- **Errors:** The ticket was closed with two tests of `test_worker_protocol.py` failing: their lists of the service's methods did not have `obsidian.draw`. Put right in the commit after it.
- **Verify:** The undo and import tests of the notes 38 passed; undo and reset 20, audio and photos undo 15, video undo 6, worker protocol and jobs 68 after that correction; mypy 41 as before.

### Review

2026-12-30: Clean. A snapshot keeps the files of the vaults as hard links, so it takes no room until an import replaces some. The repositories' part is written here and tried with ticket 9.

## Notes

Append-only running log. Each entry dated.
