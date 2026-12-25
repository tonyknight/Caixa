---
id: 20261224-03-the-database-and-the-settings
title: The database and the settings
type: feature
priority: high
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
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

- [x] The Schema's conformance checks 1 to 12 pass.
- [x] A version 1 and a version 2 database are brought to version 3 with nothing lost.
- [x] Every key of `library.yaml` is read and written back, with the comments that explain them.
- [x] A second qfoto on the same library says so and stops; a lock left by one that crashed does not block the next.
- [x] When qfoto is done, the database is one file that opens from a read-only folder.
- [x] A Python whose SQLite is older than 3.37 is told so in plain words.

## Context

D7, R3; Schema sections 4, 8, 9 and 10.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The tables and their versions
Files: `src/qfoto/data/schema/1.sql`, `2.sql`, `3.sql` (the Schema's, word for word), `src/qfoto/schema.py` (create, migrate, the SQLite version), `tests/test_schema.py` (the Schema's checks 1 to 12, migrations, the same text as the Schema document when it is there).
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: The settings file
Files: `src/qfoto/config.py`, `src/qfoto/errors.py`, `tests/test_config.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T03: A library: its folder, one qfoto at a time, one ordinary file
Files: `src/qfoto/database.py`, `src/qfoto/lock.py`, `src/qfoto/library.py`, `tests/test_library.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** A library can be made, opened to work on and opened to look at. Its database is the Schema's at version 3, word for word (a test compares them), and older versions are brought up in one transaction each. `library.yaml` holds every setting with what it means, keeps what other programs wrote, and names a setting that is wrong. A second qfoto is told so; a crash leaves no lock and loses nothing; when qfoto is done the database is one ordinary file that opens from a read-only folder.
- **Files:** `src/qfoto/schema.py`, `data/schema/*.sql`, `config.py`, `months.py`, `files.py`, `errors.py`, `lock.py`, `database.py`, `library.py`; `tests/test_schema.py`, `test_config.py`, `test_library.py`.
- **Errors:** YAML's "block or flow as it fits" put each setting in braces; each value is now written on its own.
- **Verify:** `python -m pytest -q tests`: 40 passed; `python -m mypy`: no issues.

## Review

2026-12-24, in session. **Verdict: clean, one minor.**

- *Minor:* the lock is the system's own (`flock`). A few network drives have none; work then goes on without it, as the code says.

## Notes

Append-only running log. Each entry dated.
