---
id: 20261230-05-notes-in-the-master-database
title: Notes in the master database
type: feature
priority: high
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-02-reading-a-note
subtasks: []
plan_status: done
---
## Description

**The master database:** migration 14, items, links, tags, the change log (R10; D3).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] A box of the version before gets the four tables and loses nothing.
- [x] Every note is an item with its text, date and precision, and the box's search finds it at once.
- [x] Saving the same vault again changes nothing and logs nothing. A new, changed, moved, newly linked, gone or deleted note has one line in the change log, and the others none.
- [x] A note that was moved keeps its id, also when two change names with each other; a new note in its old place gets one of its own.

## Implementation plan

Status: done
Current task: 

`save` is given all notes of a vault as they are to be, and makes the database so. What is the same is left alone. Where links lead is worked out over the whole vault each time, since a new note can make an old link work.

### T01: The tables

Files: caixa/schema.py, caixa/master.py; tests/test_obsidian_store.py

Migration 14: note_vaults, notes, note_links, note_tags. `delete_items` knows them.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_store.py tests/test_social_schema.py tests/test_identities_schema.py tests/test_perf_migrations.py

- [x] done

### T02: Saving a vault

Files: caixa/obsidian/store.py; tests/test_obsidian_store.py

Ids, items, links, tags, the change log.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_store.py; python -m mypy --python-version 3.12 caixa

- [x] done

## Completion report

- **Outcome:** Notes are items of the box, with their vaults, links and tags. Saving a vault makes the database what the vault is, and touches only what changed.
- **Files:** caixa/schema.py (migration 14), caixa/master.py, caixa/obsidian/store.py, caixa/obsidian/vault.py, tests/test_obsidian_store.py, tests/test_obsidian_vault.py
- **Errors:** A note whose link lost its end was not logged at first, because the database had already cut the link when the other note went; the links are now read before. File names that are no text are kept out and named as unreadable.
- **Verify:** 30 passed, 1 skipped (it needs a user who is not root); the neighbours 68 passed (schema, migrations, master, undo); mypy 41 as before. 10,000 notes are saved in 1.7 seconds, and saved again without a change in 0.7.

### Review

2026-12-30: Clean. The database of the large vault is 106 MB for 35 MB of notes, most of it the search index and the text it holds, as for messages.

## Notes

Append-only running log. Each entry dated.
