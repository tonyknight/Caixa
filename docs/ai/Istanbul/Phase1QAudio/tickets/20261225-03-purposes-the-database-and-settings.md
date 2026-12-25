---
id: 20261225-03-purposes-the-database-and-settings
title: Purposes, the database and settings
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-01-a-place-of-its-own-for-qaudio
subtasks: []
---
## Description

What a vault is: its folder, purpose, database and settings; with the Schema and the Rules as documents.

## Acceptance criteria

- [ ] The Schema and the Rules are written, and a test holds the database to the Schema.
- [ ] `music` and `spoken` are descriptions that a vault carries its own copy of.
- [ ] Settings are read and written back whole; a vault with a wrong one says which.
- [ ] One qaudio works on a vault at a time; a folder that another program keeps is left alone.
- [ ] The vaults of a library are found by themselves.

## Context

Requirements: D7 to D10, D20; R3; Data model.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

What a vault is, written down first, then made.

### T01: The tables, and the Schema

Files: `tools/qaudio/docs/(2026-12-25) qaudio Schema.md`, `src/qaudio/data/schema/1.sql`, `schema.py`, `database.py`, `tests/test_schema.py`, `tests/test_shared_with_qfoto.py` (Caixa's)

The document and the tables are held together by a test: the statements word for word, and a line for every column.

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: Purposes and settings

Files: `src/qaudio/data/purposes/music.yaml`, `spoken.yaml`, `purposes.py`, `config.py`, `tests/test_purposes.py`, `tests/test_config.py`

How files are filed is a list of patterns in the purpose; the first one whose fields are known is used.

Verify: as T01

- [ ] done

### T03: A vault, and the library it is in

Files: `vault.py`, `library.py`, `data/README.txt`, `tests/test_vault.py`

Making, opening, one at a time; whose folder it is; the vaults of a library.

Verify: as T01

- [ ] done

### T04: The Rules

Files: `tools/qaudio/docs/(2026-12-25) qaudio Rules.md`, the Requirements (where the two companions are)

Folders and names, fingerprints, duplicates, dates, names of people, scans, covers.

Verify: as T01

- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
