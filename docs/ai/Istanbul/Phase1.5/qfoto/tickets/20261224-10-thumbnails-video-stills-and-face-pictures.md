---
id: 20261224-10-thumbnails-video-stills-and-face-pictures
title: Thumbnails, video stills and face pictures
type: feature
priority: medium
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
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

- [x] The thumbnail cases in the Rules, section 10, pass; no thumbnail carries metadata.
- [x] A named face at each of the eight orientations gives an upright picture of that face, also from a converted photo.
- [x] Up to 12 of the largest faces for each person, cut from the full-size photo with some space around them.
- [x] A person with no marked face has none, and nothing is guessed.
- [x] Without FFmpeg, a video has a plain tile, and that is said once.
- [x] Deleting the thumbnails or faces and scanning makes them again.

## Context

R7, D25; Rules section 7.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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
- [x] done

## Completion report

- **Outcome:** each photo and video gets its two thumbnails while it is taken in: upright, in sRGB, with nothing else in them. A video's comes from FFmpeg; without it the video waits, and that is said once. Up to twelve faces for each name are cut from the full-size photo into `.qfoto/faces/`, listed in `faces.json`. An import now also brings the gallery's files up to date.
- **Files:** `src/qfoto/thumbnails.py`, `video.py`, `faces.py`, `pictures.py`, `convert.py`, `rows.py`, `intake.py`, `index.py`, `exiftool.py`, `cli.py`, `gallery/store.js`, `gallery/grid.js`; `tests/test_thumbnails.py`, `test_faces.py`, `test_intake.py`, `gallery/store.test.mjs`.
- **Errors:** the colour profile made by Pillow carries the time, so thumbnails differed from run to run: its time is fixed now. Stopped after the photos were in but before the faces or the gallery, a second import did not make up for it: it does now, and both are among the steps where the test stops an import.
- **Verify:** `python -m pytest -q tests`: 384 passed; `python -m mypy`: no issues; `node --test` (gallery and browser): 14 passed. Faces from all eight orientations and a converted HEIC looked at: upright, in place.

## Review

2026-12-24, in session. **Verdict: clean, three minors.**

- *Minor:* gone thumbnails and faces are made again by `refresh`, which the scan of ticket 11 calls; its tests cover the whole command.
- *Minor:* a photo cut short gets a thumbnail of what is there, rather than none.
- *Minor:* the size of the small thumbnail stays at 250 px until the maintainer has judged ticket 5; changing it is one line and a new version number.

## Notes

Append-only running log. Each entry dated.

### 2026-12-24
Measured after it was done: 80 photos of 12 megapixels, copied, checked, read and drawn by 4 workers. Reading a JPEG at half its size where that is enough made drawing twice as fast (T04).
