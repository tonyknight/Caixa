---
id: 20261225-03-purposes-the-database-and-settings
title: Purposes, the database and settings
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-01-a-place-of-its-own-for-qaudio
subtasks: []
---
## Description

What a vault is: its folder, purpose, database and settings; with the Schema and the Rules as documents.

## Acceptance criteria

- [x] The Schema and the Rules are written, and a test holds the database to the Schema.
- [x] `music` and `spoken` are descriptions that a vault carries its own copy of.
- [x] Settings are read and written back whole; a vault with a wrong one says which.
- [x] One qaudio works on a vault at a time; a folder that another program keeps is left alone.
- [x] The vaults of a library are found by themselves.

## Context

Requirements: D7 to D10, D20; R3; Data model.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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

- [x] done

### T03: A vault, and the library it is in

Files: `vault.py`, `library.py`, `tests/test_vault.py`

Making, opening, one at a time; whose folder it is; the vaults of a library.

Verify: as T01

- [x] done

### T04: The Rules

Files: `tools/qaudio/docs/(2026-12-25) qaudio Rules.md`, the Requirements (where the two companions are)

Folders and names, fingerprints, duplicates, dates, names of people, scans, covers.

Verify: as T01

- [x] done

## Completion report

- **Outcome:** the Schema and the Rules are written, and kept with the tool. The tables are the Schema's word for word, and the Schema says for every value where it comes from; tests hold them together. `music` and `spoken` are descriptions a vault carries its own copy of; where files go is a list of patterns in them. Settings are read and written whole, and a wrong one is named. A vault can be made, opened to work or to look, and made anew beside the old one; one qaudio at a time; folders kept by iTunes, Apple Music, Apple Photos or qfoto are left alone, but for Apple Music's when used where it lies. The vaults of a library are found.
- **Files:** `tools/qaudio/docs/`, `src/qaudio/` (`schema.py`, `database.py`, `purposes.py`, `config.py`, `vault.py`, `library.py`, `data/`), `tests/`, the Requirements (where the companions are).
- **Errors:** none.
- **Verify:** qaudio's tests 54 passed, `mypy` no issues in 14 files; `tests/test_shared_with_qfoto.py` 5 passed.

## Review

2026-12-25, in session. **Verdict: clean.** The note for an heir, `README.txt`, comes with the page that it describes (ticket 4), and in full with ticket 22.

Decided while writing the Rules, within D16 to D21: an album nobody is named for goes to `Unsorted/<album>/`; when no tag names the album's artist, it is the artist of at least half its songs, else "of many artists"; an artist who has a folder keeps it.

## Notes

Append-only running log. Each entry dated.
