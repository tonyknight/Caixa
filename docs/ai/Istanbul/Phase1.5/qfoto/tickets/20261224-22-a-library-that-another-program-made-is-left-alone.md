---
id: 20261224-22-a-library-that-another-program-made-is-left-alone
title: A library that another program made is left alone
type: bug
priority: high
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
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

- [x] A `.qfoto` folder with anything in it and no `library.yaml` is refused by import, scan and a dry run, in words that say what to do, and nothing in it changes.
- [x] A complete library that another program made is refused by every command, and nothing in it changes: not its database, not by a lock.
- [x] A library that qfoto had only begun to make when it was stopped is made anew without asking.
- [x] qfoto's own libraries open as before, those of an older version too.

## Context

`src/qfoto/library.py` (ticket 03). The Schema's table `cx_library` says which program made a library, in
`created_by_app`. Requirements: qfoto shares no library with another program.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: Whose library it is, before anything is written
Files: `src/qfoto/library.py`, `src/qfoto/intake.py`, `src/qfoto/cli.py`, `src/qfoto/commands.py`, `tests/test_library.py`, `tests/test_cli.py`; the Rules, where importing begins.
Who made a library is read from its database, opened only to look, before the lock and before any change. A folder with no settings in it is refused unless it holds only what qfoto itself had begun.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** Before anything is written, a lock too, qfoto reads from the library's database which program made it. A library of another program, or a `.qfoto` folder with something in it and no settings, is refused by `import`, its dry run, `scan`, `rebuild` and `serve`, in words that say what to do; nothing in it changes. A library that qfoto had only begun when it was stopped, which could not be begun again before, now is. One that lost its settings says so.
- **Files:** `src/qfoto/library.py`, `intake.py`, `cli.py`; `tests/test_library.py`; the Rules, section 5; qfoto's README.
- **Errors:** the fault itself: a new library was made among another program's files, and tables added to its database. Found by asking, before the maintainer's trial, what happens in a folder that such a program already keeps.
- **Verify:** `python -m pytest -q tests`: 562 passed; `python -m mypy`: no issues in 39 files; `node --test` (gallery and browser): 119 passed. Of the new tests, 21 failed before the change. The other's folder is compared byte for byte before and after each command, with a database left in SQLite's write-ahead mode too.

## Review

2026-12-24, in session. **Verdict: clean, one minor.**

- *Minor:* where another program's library has lost its database, or it is broken, nothing says whose it was, and `qfoto rebuild` would make one in its place. Nothing that can still be read is lost by it.

## Notes

Append-only running log. Each entry dated.
