---
id: 20261224-10-thumbnails-video-stills-and-face-pictures
title: Thumbnails, video stills and face pictures
type: feature
priority: medium
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-08-jpegs-from-heic-raw-and-tiff
- 20261224-09-reading-all-the-metadata
subtasks: []
---
## Description

Both thumbnails for every photo, at the specification ticket 5 settled; a still for each video when
FFmpeg is there; and pictures cut from the faces the photos already name.

## Acceptance criteria

- [ ] The thumbnail cases in the Rules, section 10, pass; no thumbnail carries metadata.
- [ ] A named face at each of the eight orientations gives an upright picture of that face, also from a converted photo.
- [ ] Up to 12 of the largest faces for each person, cut from the full-size photo with some space around them.
- [ ] A person with no marked face has none, and nothing is guessed.
- [ ] Without FFmpeg, a video has a plain tile, and that is said once.
- [ ] Deleting the thumbnails or faces and scanning makes them again.

## Context

R7, D25; Rules section 7.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: Drawing the two thumbnails, and a video's still
Files: `src/qfoto/thumbnails.py`, `src/qfoto/pictures.py`, `src/qfoto/convert.py` (a RAW's picture), `src/qfoto/video.py`, `tests/test_thumbnails.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

### T02: During an import, and made again when they are gone
Files: `src/qfoto/intake.py`, `src/qfoto/thumbnails.py` (`refresh`), `src/qfoto/rows.py`, `src/qfoto/cli.py`, `src/qfoto/index.py` and `src/qfoto/gallery/store.js` (names too long for a thumbnail), `tests/test_thumbnails.py`, `tests/test_intake.py`, `tests/gallery/store.test.mjs`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`, `node --test 'tools/qfoto/tests/gallery/*.test.mjs'`
- [x] done

### T03: Face pictures
Files: `src/qfoto/faces.py`, `src/qfoto/intake.py`, `tests/test_faces.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
