---
id: 20261230-09-update-from-a-repository
title: Update from a repository
type: feature
priority: high
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-07-undo-reset-and-drawing-again
- 20261230-08-carrying-over-the-history-of-a-repository
subtasks: []
plan_status: done
---
## Description

**Update:** new commits, renames, reorganized folders, deletions, a rewritten history, a vault that has become a repository, undo (R7, R9; D16 to D18).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] After an update the box has the notes, the folders and the history of the vault's branch, no more and no less, for any changes in Git (tried on histories made by chance).
- [x] A note that is renamed, or whose folder is reorganized, stays the same note. One that is removed from Git leaves the box: file, database, reader; its folder too when it is left empty.
- [x] A history that was written anew takes the place of the old one: what was taken out of it is in no file and no object of the box's repository.
- [x] A vault that has become a repository, or is none any more, is brought up to date; the preview names the notes that leave.
- [x] What somebody changed or added in the box is not lost, nor what they committed in the box's repository.
- [x] Stopped or killed at any moment, it can be run again and ends the same. Undoing puts back everything, the repository too.
- [x] With 10,000 notes and 1,500 commits, 5 changed notes take 15 seconds at most, and nothing new 5.

## Implementation plan

Status: done
Current task: 

The code of ticket 8 compares by the history already (`follow`). This ticket tries it on every kind of change, closes what is missing, and takes a shorter way when nothing is new.

### T01: Every kind of change

Files: tests/test_obsidian_update.py; caixa/obsidian/importing.py, git.py

Commits, renames, folders, removals, branches, a history written anew, a vault that becomes a repository or is none any more, work in the box, stopping, undo.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_update.py tests/test_obsidian_undo.py

- [x] done

### T02: Nothing new

Files: caixa/obsidian/importing.py; tests/test_obsidian_update.py

When neither the commit nor the settings changed, nothing is read or drawn again; only the box's files are looked at.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_update.py; python -m mypy --python-version 3.12 caixa

- [x] done

## Completion report

- **Outcome:** The box follows a vault's repository: new commits, renamed notes and reorganized folders, removals, another branch, a history written anew, a vault that becomes a repository or is none any more. Nothing that somebody did in the box is lost, their own commits there neither. With nothing new, nothing is read or drawn again; that goes for plain folders too.
- **Files:** caixa/obsidian/git.py, importing.py, reader.py, store.py, undo.py, caixa/collectors/obsidian.py, caixa/reset.py, tests/fixtures/note_vaults.py, tests/test_obsidian_update.py and neighbours
- **Errors:** Two found by the tests: a new note could get the id of one that went in the same update (the database refused it); and an import killed before the reader was drawn could be taken for whole by the new short way. Both put right.
- **Verify:** The vault tests 143 passed, reset and undo 20; mypy 41 as before. 60 more histories made by chance were followed step by step once, all right. 10,000 notes with 1,500 commits: 5 changed notes 9.1 s (R14: 15), nothing new 1.9 s (R14: 5).

### Review

2026-12-30: Clean. A repository in the box that somebody has worked in is kept as `.git (changed in the box)`.

## Notes

Append-only running log. Each entry dated.
