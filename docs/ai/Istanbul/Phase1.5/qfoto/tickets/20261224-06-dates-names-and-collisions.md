---
id: 20261224-06-dates-names-and-collisions
title: Dates, names and collisions
type: feature
priority: medium
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
notes: ''
parent:
depends_on:
- 20261224-02-made-up-photos-a-small-family-and-a-very-large
- 20261224-03-the-database-and-the-settings
subtasks: []
---
## Description

The one parser that reads every date, and the rules for folders, names, the three digits, partial
dates and names already taken.

## Acceptance criteria

- [x] The parser passes its table of at least 20 date strings, valid and invalid.
- [x] Every naming case in the Rules, section 10, passes, partial dates included.
- [x] The results are the same under other system languages and time zones.
- [x] 50 files with one name and 10 workers: none lost, none overwritten.
- [x] Names that differ only in case do not overwrite each other on a disk that ignores case.

## Context

R5, D5, D13; Rules sections 2 to 4 and 10.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The one parser that reads every date
Files: `src/qfoto/dates.py`, `tests/photos/dates.json` (the table), `tests/test_dates.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests/test_dates.py && python -m mypy`
- [x] done

### T02: Folders, names, and names already taken
Files: `src/qfoto/naming.py`, `tests/photos/names.json`, `tests/test_naming.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** `dates.parse` reads every date and keeps how much of it is known; `naming.folder` and `naming.name` say where a photo goes and what it is called; `naming.place` puts a file under the first free name in one step that never replaces anything, on disks with or without links.
- **Files:** `src/qfoto/dates.py`, `naming.py`; `tests/photos/dates.json` (39 dates), `names.json` (20 names), `tests/test_dates.py`, `test_naming.py`.
- **Errors:** none left. Settled on the way, and not said in the Rules: a day whose time is blank keeps the day; an impossible offset is dropped and the date kept; a time without seconds gives `(2019-07-04) 18-30 <original name>`; a name that would be longer than 255 bytes is cut; a partly dated name is not given its date twice.
- **Verify:** `python -m pytest -q tests`: 109 passed; `python -m mypy`: no issues.

## Review

2026-12-24, in session. **Verdict: clean, one minor.**

- *Minor:* a disk that ignores case is played by a stand-in in the tests: the container has none. The testing guide has the maintainer's Mac check it.

## Notes

Append-only running log. Each entry dated.
