---
id: 20261224-22-a-library-that-another-program-made-is-left-alone
title: A library that another program made is left alone
type: bug
priority: high
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on: []
subtasks: []
---
## Description

A Master Folder may already have a hidden `.qfoto` folder that something else made: another program that
keeps to the same rules, or a library whose settings were lost. `qfoto scan` and `qfoto import` then made a
new library inside it, among the other's files, and added their tables to a database called `qfoto.db` that
was there. `qfoto rebuild` would have put a new database in the place of another program's. Found on
2026-12-24 while preparing the maintainer's trial with real photos. No photo is touched by it, but the
other program's library is.

## Acceptance criteria

- [ ] A `.qfoto` folder with anything in it and no `library.yaml` is refused by import, scan and a dry run, in words that say what to do, and nothing in it changes.
- [ ] A complete library that another program made is refused by every command, and nothing in it changes: not its database, not by a lock.
- [ ] A library that qfoto had only begun to make when it was stopped is made anew without asking.
- [ ] qfoto's own libraries open as before, those of an older version too.

## Context

`src/qfoto/library.py` (ticket 03). The Schema's table `cx_library` says which program made a library, in
`created_by_app`. Requirements: qfoto shares no library with another program.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task:

### T01: Whose library it is, before anything is written
Files: `src/qfoto/library.py`, `src/qfoto/intake.py`, `src/qfoto/cli.py`, `src/qfoto/commands.py`, `tests/test_library.py`, `tests/test_cli.py`; the Rules, where importing begins.
Who made a library is read from its database, opened only to look, before the lock and before any change. A folder with no settings in it is refused unless it holds only what qfoto itself had begun.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
