---
id: 20261224-28-street-maps-come-by-themselves
title: Street maps come by themselves
type: feature
priority: medium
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

The maintainer, 2026-12-24, of street maps being off until asked for: "The whole point of this is to show
right where the photo was shot. There is no privacy issue." And then: "Make maps automatic."

## Acceptance criteria

- [x] An import, a scan and a rebuild download the street maps that are missing, without being asked.
- [x] A library made before this gets them too.
- [x] They can be turned off, and on, by the command and the menu.
- [x] Without a network the work itself is done, and one line says that the maps come later.
- [x] The README says where the maps come from. No test downloads real maps.

## Context

Requirements D29; ticket 27.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: On by default, and how to turn them off
Files: `src/qfoto/config.py`, `streets.py`, `pmtiles.py`, `cli.py`, `interview.py`, the README, `docs/`, `tests/`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** An import, a scan and a rebuild download the street maps that are missing, without being asked, also in libraries made before. `qfoto maps --off`, the menu or `library.yaml` turns them off. Without a network one line says that the next import or scan will try again.
- **Files:** `config.py`, `streets.py`, `pmtiles.py`, `cli.py`, `interview.py`, the README, the Schema, "Using qfoto from another program", and the tests.
- **Errors:** none left.
- **Verify:** `python -m pytest -q tests`: 618 passed; `python -m mypy`: no issues in 43 files; `node --test` on the gallery: 123 passed. With the live server: an import of 40 made-up photos brought 24 pieces, and a scan of a library without the setting brought them too.

## Review

2026-12-24. **Verdict: clean, with minors.**

- Minor: another program that calls `take_in`, `scan` or `rebuild` calls `maps` itself.

## Notes

Append-only running log. Each entry dated.
