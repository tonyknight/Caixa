---
id: 20261224-27-street-maps-of-where-the-photos-were-taken
title: Street maps of where the photos were taken
type: feature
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

The maintainer, 2026-12-24: "Let's download on demand maps with detailed street view wherever images are
pinpointed. Let's add a hook in our db rebuild options to update map details. We should store the map parts
inside a map cache inside .qfoto."

The built-in map (Natural Earth, 4.5 MB) stops at the region, and the small map beside a photo opened at a
zoom that shows some 280 km.

## Acceptance criteria

- [ ] `qfoto maps` downloads street maps of the places photos were taken, and only those, into `.qfoto/map-cache/`.
- [ ] Nothing is downloaded unless its owner asked for street maps; then imports, scans and rebuilds get what is missing.
- [ ] `qfoto rebuild --maps` downloads all of it again, as the map is today.
- [ ] The gallery shows them with nothing running and no network; the small map opens at the street.
- [ ] Without a network, the import, scan or rebuild itself does not fail.
- [ ] OpenStreetMap is credited on the map.

## Context

Requirements D20, D29; `src/qfoto/world.py`, `gallery/chart.js`, `gallery/map.js`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: The maps, from the archive to the cache
Files: `src/qfoto/pmtiles.py`, `src/qfoto/streets.py`, `src/qfoto/config.py`, `src/qfoto/index.py`, `src/qfoto/serve.py`, `tests/made_map.py`, `tests/test_streets.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: The command, the hooks and the interview
Files: `src/qfoto/cli.py`, `src/qfoto/commands.py`, `src/qfoto/interview.py`, `tests/test_streets.py`, `tests/test_interview.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T03: The gallery draws them
Files: `src/qfoto/gallery/chart.js`, `map.js`, `gallery.js`, `gallery.css`, `tests/browser/streets.test.mjs`.
Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`
- [ ] done

### T04: The live source, and the documentation
Files: `README.md`, `docs/`, the Rules.
Verify: `qfoto maps` on a library with positions, against the live source.
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
