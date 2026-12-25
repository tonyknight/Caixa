---
id: 20261224-27-street-maps-of-where-the-photos-were-taken
title: Street maps of where the photos were taken
type: feature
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

The maintainer, 2026-12-24: "Let's download on demand maps with detailed street view wherever images are
pinpointed. Let's add a hook in our db rebuild options to update map details. We should store the map parts
inside a map cache inside .qfoto."

The built-in map (Natural Earth, 4.5 MB) stops at the region, and the small map beside a photo opened at a
zoom that shows some 280 km.

## Acceptance criteria

- [x] `qfoto maps` downloads street maps of the places photos were taken, and only those, into `.qfoto/map-cache/`.
- [x] Nothing is downloaded unless its owner asked for street maps; then imports, scans and rebuilds get what is missing.
- [x] `qfoto rebuild --maps` downloads all of it again, as the map is today.
- [x] The gallery shows them with nothing running and no network; the small map opens at the street.
- [x] Without a network, the import, scan or rebuild itself does not fail.
- [x] OpenStreetMap is credited on the map.

## Context

Requirements D20, D29; `src/qfoto/world.py`, `gallery/chart.js`, `gallery/map.js`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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
- [x] done

### T04: The live source, and the documentation
Files: `README.md`, `docs/`, the Rules.
Verify: `qfoto maps` on a library with positions, against the live source.
- [x] done

## Completion report

- **Outcome:** Wherever a photo has a position, the gallery can show streets, buildings, parks, water and the names of the streets, from the folder and without a network. `qfoto maps FOLDER`, or the menu, asks for them; import, scan and rebuild then download what is missing, and `rebuild --maps` downloads all of them again. They are kept in `.qfoto/map-cache/`. A photo's own small map opens on its street.
- **Files:** `pmtiles.py` and `streets.py` (new), `cli.py`, `commands.py`, `config.py`, `index.py`, `interview.py`, `serve.py`, `gallery/chart.js`, `gallery/map.js`, `gallery/gallery.css`, the README, the Schema and "Using qfoto from another program".
- **Errors:** The browser tests found two in the drawing: street names that never came when the map rested before its street file had arrived, and a complaint on a slow start, from the correction of the first. Both are corrected. The archive's directories were read one at a time (28 s for 310 pieces, now 20 s with three workers, and the same pieces).
- **Verify:** `python -m pytest -q tests`: 618 passed; `python -m mypy`: no issues in 43 files; `node --test` on the gallery: 123 passed. With the live server and 64 made-up photos in 16 places: 310 pieces, 12 MB. By place: Tokyo 1.6 MB, New York 1.1, Lisbon 1.0, Faro 0.4, a Swiss valley 0.3, Yellowstone 0.1. Not tried: a library with thousands of places, a Mac, Safari and Firefox.

## Review

2026-12-24. **Verdict: clean, with minors.**

- Minor: a square that has no photo near it any more stays until all are downloaded again.
- Minor: at the edge of what was downloaded, streets end at a straight line and the coarser map goes on.
- Minor: places have their names in the local language and script, as they are in OpenStreetMap.

## Notes

Append-only running log. Each entry dated.
