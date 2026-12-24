---
id: 20261224-15-smart-albums-and-albums
title: Smart albums and albums
type: feature
priority: medium
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
notes: ''
parent:
depends_on:
- 20261224-13-the-left-panel-the-search-box-and-the-address
subtasks: []
---
## Description

Smart albums, a name and a query, first in the left panel; ordinary albums under them; and the
readable file that keeps both. Making and changing them in the gallery is ticket 17.

## Acceptance criteria

- [x] A smart album opened from the folder shows what its query finds now.
- [x] `albums.yaml` is written after each change, holds one readable entry for each, and brings all of them back after `rebuild`.
- [x] Albums keep their photos through edits, renames, moves and a rebuild.
- [x] Folders of albums and smart albums, in their order.
- [x] The counts of 30 smart albums at 200,000 photos never hold up the gallery.
- [x] `album:` finds an album's photos.

## Context

R10, D8, D19; Schema sections 4.2 and 5.10.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: Smart albums and albums in the database, and in a file
Files: `src/qfoto/albums.py`, `album_changes.py`, `index.py`, `rebuild.py`, `scan.py`, `intake.py`, `cli.py`, `tests/test_albums.py`, `tests/test_index.py`
Making, changing, ordering and removing them, each time followed by `albums.yaml` and by `gallery/data/albums.js`. In the file each is a readable entry, folders with what they hold; an album's photo is a line with the first 16 characters of its original fingerprint and its path. A rebuild reads the file: by fingerprint and path, by fingerprint, by path. Photos that are not found stay in the file, and join their album when they are back.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: Smart albums and albums in the gallery
Files: `src/qfoto/gallery/albums.js`, `search.js`, `suggest.js`, `tree.js`, `panel.js`, `about.js`, `info.js`, `gallery.js`, `gallery.css`, `index.py`, `tests/gallery/albums.test.mjs`, `tests/browser/albums.test.mjs`
Two sections at the top of the left panel, smart albums first, with their folders. A smart album's link is its query; an album's is `album:`, with its folder when the name alone is not enough. Counts of smart albums are worked out when nothing else is going on, in steps, and remembered until the library changes. The panel on the right names a photo's albums.
Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' && node --test 'tools/qfoto/tests/browser/*.test.mjs'`
- [x] done

### T03: Thirty smart albums at 200,000 photos
Files: `tests/speed/measure.mjs`, `tests/big_library.py`
The longest pause while thirty smart albums are counted, with the targets of scrolling (50 and 150 ms).
Verify: `node tests/speed/measure.mjs <big library>`
- [x] done

## Completion report

- **Outcome:** smart albums and albums, in folders, are made and changed with Python calls (`album_changes`; the served gallery uses them in ticket 17). Each change is at once in the database, in `.qfoto/albums.yaml` and in the gallery, where they are the first two sections of the left panel. A rebuild brings all of them back.
- **Files:** `src/qfoto/albums.py`, `album_changes.py`, `index.py`, `rebuild.py`, `scan.py`, `intake.py`, `cli.py`; `src/qfoto/gallery/albums.js`, `search.js`, `suggest.js`, `panel.js`, `info.js`, `about.js`, `gallery.js`, `gallery.css`; `tests/test_albums.py`, `tests/gallery/albums.test.mjs`, `tests/browser/albums.test.mjs`, `tests/speed/measure.mjs`.
- **Errors:** none left. Redrawing the panel for every count would have held up a filtered gallery; only the number itself is written now.
- **Verify:** `python -m pytest -q tests` and `python -m mypy`: all passed; `node --test` (gallery and browser): 63 passed. At 200,000 photos, while thirty smart albums are counted, the longest pause in scrolling is 17 ms, and 67 ms slowed six times (targets 50 and 150); all are counted in 0.3 and 1.6 s. Screenshots looked at.

## Review

2026-12-24, in session. **Verdict: clean, two minors.**

- *Minor:* a photo that a rebuild does not find stays in `albums.yaml` under `not found`, and is in its album again when it is back. The Requirements did not ask for it; without it a disk that is away for a moment would cost people their albums.
- *Minor:* an album's name must differ from the others in its folder; `album:Trips/Summer` tells two apart, as levels do elsewhere.

## Notes

Append-only running log. Each entry dated.
