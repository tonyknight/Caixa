---
id: 20261229-03-purposes-the-database-and-settings
title: Purposes, the database and settings
type: feature
priority: high
status: done
created: 2026-12-29
updated: 2026-12-29
closed: 2026-12-29
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Vaults and their two purposes, the tables, the settings, and the two documents: the Schema and the Rules.

## Acceptance criteria

- [x] A vault says what it is for in `.qvideo/purpose.yaml`; `entertainment` and `home` come with qvideo.
- [x] The database has versions that only go forward, and one qvideo at a time uses a vault.
- [x] The Schema and the Rules are in `tools/qvideo/docs/`, and a test holds them to the code.
- [x] Nothing is written into a folder that another program keeps, without being asked.

## Context

Requirements: D6 to D8; the data model; R7.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

What a vault is: its purpose, its tables and its settings, and the two documents that say how all of it is meant.

### T01: The tables and the Schema

Files: `tools/qvideo/src/qvideo/` (`schema.py`, `database.py`, `data/schema/1.sql`), `docs/(2026-12-29) qvideo Schema.md`, `tests/test_schema.py`

The tables of the data model, word for word in the Schema, which also says where every value comes from.

Verify: `cd tools/qvideo && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: Purposes, settings and vaults

Files: `src/qvideo/` (`purposes.py`, `config.py`, `vault.py`, `data/purposes/*.yaml`, `data/README.txt`), `tests/test_purposes.py`, `tests/test_vault.py`

As in qaudio: a vault says what it is for, exists once its settings are written, and is not begun where another program keeps its files.

Verify: the same

- [x] done

### T03: The Rules

Files: `docs/(2026-12-29) qvideo Rules.md`, `tests/test_documents.py`

Folders, names, fingerprints, dates, tags, stills and scans, before the code that follows them.

Verify: the same

- [x] done

## Completion report

- **Outcome:** A vault says what it is for (`entertainment`, `home`), has its settings and its tables, and is not begun where another program keeps its files. The Schema and the Rules are written before the code that follows them: the tables word for word, where every value comes from, how names, dates and tags are read, what plays where, how stills are chosen.
- **Files:** `tools/qvideo/src/qvideo/` (`schema`, `database`, `purposes`, `config`, `vault`, `data/`), `tools/qvideo/docs/`, `tools/qvideo/tests/`, `tests/test_shared_with_qfoto.py`
- **Errors:** none
- **Verify:** 70 passed; `mypy` no issues in 15 files; `tests/test_shared_with_qfoto.py` 13 passed

## Review

2026-12-29, in session. **Verdict: clean.** `names.yaml` and `tags.yaml` are described in the Rules and come with tickets 7 and 16.

## Notes

Append-only running log. Each entry dated.
