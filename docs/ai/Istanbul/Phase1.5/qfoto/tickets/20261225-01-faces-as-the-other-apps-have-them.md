---
id: 20261225-01-faces-as-the-other-apps-have-them
title: Faces as the other apps have them
type: feature
priority: medium
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on: []
subtasks: []
---
## Description

The maintainer, 2026-12-25, after trying qfoto with their own photos: the detail view needs boxes around the
faces, with a control in its toolbar; and faces are to be cut out as the maintainer's other apps do it:

- about 20% larger than the marked area, to have the whole face;
- saved in folders that follow the nested tag of the person, such as `People/Family/Ana Silva`, where all the
  faces of that person are;
- named as the photo is that they come from, not by something of the database's.

Asked meanwhile: the photo's name is the one it has in the library. A name with no nested tag gets no picture:
"Do not make up a path if it does not exist." And on portrait photos the boxes of the other apps, which do not
turn them, line up: faces are marked on the photo as it is seen.

## Acceptance criteria

- [x] Every named face whose photo has a nested tag ending in that name is cut out, about 20% larger, into the
      folders of that tag, with the photo's name; two that would have one name are told apart by a number.
- [x] A name without such a tag has no picture.
- [x] A face is in its place at every orientation, taken as marked on the photo as it is seen; a conversion
      leaves the places as they are written.
- [x] The pictures follow the photos: a tag, a name, a place or a photo that changes changes them; what is no
      longer right is removed, the earlier form's pictures too.
- [x] The detail view draws a box with the name around each face, also when the photo is made larger or moved.
      A button and a key show and hide them, and the choice is remembered.
- [x] Cutting shares its work among the workers, and says how far it is.

## Context

Requirements D25, R7 and R12; tickets 10, 14 and 18 (20261224).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: Faces are marked on the photo as it is seen
Files: `src/qfoto/regions.py`, `convert.py`, `faces.py`, `data/schema/1.sql`, the Schema, `tests/`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: Cut 20% larger, into the folders of the nested tag, named as the photo
Files: `src/qfoto/faces.py`, `naming.py`, `intake.py`, `scan.py`, `commands.py`, `docs/`, the README, `tests/`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T03: The boxes in the detail view, and their button
Files: `src/qfoto/index.py`, `gallery/detail.js`, `gallery/gallery.js`, `gallery/gallery.css`, the README, `tests/browser/detail.test.mjs`.
Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`
- [x] done

## Completion report

- **Outcome:** Every named face whose photo has a nested tag ending in that name is cut out, 20% larger than it is marked, into the folders of that tag under `.qfoto/faces/`, with the photo's name in the library. Without such a tag there is no picture. The detail view draws a box with the name around each face; the **Faces** button or B shows and hides them, and the choice is remembered. Faces are taken as marked on the photo as it is seen. The next scan or import of an older library removes the earlier pictures and makes the new ones.
- **Files:** `faces.py`, `regions.py`, `convert.py`, `naming.py`, `index.py`, `intake.py`, `scan.py`, `rebuild.py`, `commands.py`, `gallery/detail.js`, `gallery.js`, `gallery.css`, the Schema, the README, "Using qfoto from another program", and the tests.
- **Errors:** found and put right on the way: a scan after an update left the details of unchanged photos in the earlier form; they are written again now.
- **Verify:** `python -m pytest -q tests`: 616 passed; `python -m mypy`: no issues in 43 files; `node --test` on the gallery: 124 passed. 480 faces of 240 photos of 12 megapixels were cut in 6 s by 3 workers.

## Review

2026-12-25. **Verdict: clean, with minors.**

- Minor: a TIFF, HEIC or RAW with faces, stored turned and taken in before this, had its faces turned when it was converted; those stay beside their place until it is taken in again.
- Minor: programs that mark faces on the photo as it is stored are not told apart (Requirements, Risks).
- Minor: a renamed photo has its faces cut again rather than renamed.

## Notes

Append-only running log. Each entry dated.
