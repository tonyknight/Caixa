---
id: 20261230-01-the-rules-and-the-made-up-vaults
title: The Rules, and the made-up vaults
type: feature
priority: high
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

**The Rules, and the made-up vaults** (R1; D1).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] The Rules say how links, tags, properties, dates and text are read, each with a table of examples, and nothing in them contradicts the Requirements.
- [x] The small vault is made as a folder and as a repository, and twice the same: the same files, and the same commits.
- [x] It has every rule in it, and a list of where each of its links leads.
- [x] The hostile vault has pieces that would run, load or send something, and a repository whose settings run programs.
- [x] The large one has 10,000 notes and 1,500 commits, and is made in seconds.

## Implementation plan

Status: done
Current task: 

The Rules come first, since every later test is taken from them. The vaults are made by code, never committed as files: names with accents and a repository inside a repository do not travel well.

### T01: The Rules

Files: docs/ai/Istanbul/Obsidian/(2026-12-30) Obsidian Rules.md

From Obsidian's own help, with what it does not say marked as Caixa's choice.

Verify: read against the Requirements

- [x] done

### T02: The made-up vaults

Files: tests/fixtures/note_vaults.py, tests/fixtures/README.md, tests/test_note_vaults.py

A small vault with its later changes, a hostile one, a large one.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_note_vaults.py

- [x] done

## Completion report

- **Outcome:** The Rules are written, eleven sections with tables, and code makes the made-up vaults: a small one as a folder and as a repository with a past, a hostile one, and a large one.
- **Files:** docs/ai/Istanbul/Obsidian/(2026-12-30) Obsidian Rules.md, tests/fixtures/note_vaults.py, tests/fixtures/README.md, tests/test_note_vaults.py
- **Errors:** None.
- **Verify:** test_note_vaults 6 passed. The large vault, 35 MB, is made in 0.7 seconds, with its 1,500 commits in 2.9.

### Review

2026-12-30: Clean. The hostile repository was seen to run its program under Git's usual commands, so that later tests that nothing runs mean something.

## Notes

Append-only running log. Each entry dated.
