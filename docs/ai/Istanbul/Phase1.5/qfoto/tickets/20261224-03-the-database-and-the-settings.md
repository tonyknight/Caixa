---
id: 20261224-03-the-database-and-the-settings
title: The database and the settings
type: feature
priority: high
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-01-a-place-of-its-own-for-qfoto
subtasks: []
---
## Description

The Schema's database at version 3, its migrations, the settings file, and the rule that only one
qfoto works on a library at a time.

## Acceptance criteria

- [ ] The Schema's conformance checks 1 to 12 pass.
- [ ] A version 1 and a version 2 database are brought to version 3 with nothing lost.
- [ ] Every key of `library.yaml` is read and written back, with the comments that explain them.
- [ ] A second qfoto on the same library says so and stops; a lock left by one that crashed does not block the next.
- [ ] When qfoto is done, the database is one file that opens from a read-only folder.
- [ ] A Python whose SQLite is older than 3.37 is told so in plain words.

## Context

D7, R3; Schema sections 4, 8, 9 and 10.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: The tables and their versions
Files: `src/qfoto/data/schema/1.sql`, `2.sql`, `3.sql` (the Schema's, word for word), `src/qfoto/schema.py` (create, migrate, the SQLite version), `tests/test_schema.py` (the Schema's checks 1 to 12, migrations, the same text as the Schema document when it is there).
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [ ] done

### T02: The settings file
Files: `src/qfoto/config.py`, `src/qfoto/errors.py`, `tests/test_config.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [ ] done

### T03: A library: its folder, one qfoto at a time, one ordinary file
Files: `src/qfoto/database.py`, `src/qfoto/lock.py`, `src/qfoto/library.py`, `tests/test_library.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
