---
id: 20261230-08-carrying-over-the-history-of-a-repository
title: Carrying over the history of a repository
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

**Reading a repository safely, and carrying its history over** (R7, R8; D13 to D15, D19).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] A repository comes in with every commit that touched a note: date, author, message, merges. The box has the notes of its last commit byte for byte, and nothing of the vault that is no note, not in its history either.
- [x] For any history the box's repository has the same notes at every commit as the vault's (tried on made-up histories with branches, merges and renames, made by chance).
- [x] A note's first commit says when it was written, if it does not itself, and its last when it changed; both are found through renames and folders that were reorganized.
- [x] A hostile repository runs nothing and asks nobody. The vault, `.git` included, is the same before and after, byte for byte.
- [x] What is not committed stays out and is named in the preview. Without Git, a repository is refused with a sentence that says what to install.
- [x] A folder deep in a larger repository, and one without a commit, are vaults of the first kind.

## Implementation plan

Status: done
Current task: 

Git's own export is read by Caixa, which leaves out what is no note and writes the rest to Git's import: that gives a repository of the box's own, made anew as a whole each time (20,000 commits take about 4 seconds). While it is read, each note is followed through its renames, which gives its dates and the number of its versions.

### T01: Reading a repository safely

Files: caixa/obsidian/git.py; tests/test_obsidian_git.py

Every program, hook, connection and lock switched off; what the last commit has; what is not committed.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_git.py

- [x] done

### T02: Its history

Files: caixa/obsidian/git.py; tests/test_obsidian_git.py

The export followed commit by commit, and written to a repository of the box's own.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_git.py

- [x] done

### T03: Into the box

Files: caixa/obsidian/importing.py, taking.py, caixa/collectors/obsidian.py; tests/test_obsidian_repository.py

The preview, the notes, the dates, the box's repository in its place.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_repository.py tests/test_obsidian_import.py; python -m mypy --python-version 3.12 caixa

- [x] done

## Completion report

- **Outcome:** A vault that is a repository comes in as its last commit has it, with every commit that touched a note. The box gets a repository of its own, made as a whole each time. When a note was written and changed is known from its commits. The preview names what is not committed.
- **Files:** caixa/obsidian/git.py, importing.py, taking.py, files.py, caixa/collectors/obsidian.py, tests/fixtures/note_box.py, tests/test_obsidian_git.py, tests/test_obsidian_repository.py
- **Errors:** A field called `git` hid the module of that name (found by mypy); renamed.
- **Verify:** The repository tests 42 passed, among them 12 histories made by chance that are the same at every commit; import, undo, files, store and reader 67, collector contract 33; mypy 41 as before. 10,000 notes with 1,500 commits: preview 4.0 s, import 12.7 s (R14 asks for 90).

### Review

2026-12-30: Clean. The new repository is made before any file is changed, so that a history that is not whole changes nothing. With nothing new it takes 6.8 s where R14 asks for 5: that is part of ticket 9.

## Notes

Append-only running log. Each entry dated.
