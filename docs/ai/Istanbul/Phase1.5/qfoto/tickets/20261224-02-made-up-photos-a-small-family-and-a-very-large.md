---
id: 20261224-02-made-up-photos-a-small-family-and-a-very-large
title: 'Made-up photos: a small family and a very large library'
type: feature
priority: high
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-01-a-place-of-its-own-for-qfoto
- 20261224-03-the-database-and-the-settings
subtasks: []
---
## Description

The photos every later test uses, drawn by a script: a small family of real image and video files with
every kind of metadata, and a very large library made on demand for the speed tests.

## Acceptance criteria

- [ ] The small family has JPEG, HEIC, PNG, WebP, GIF, TIFF and RAW files, and videos; what the container cannot make is said, and how it is stood in for.
- [ ] Between them they hold all 67 tags in EXIF, IPTC and XMP, sidecars, nested tags in every scheme, conflicting captions, a named face at each of the eight orientations, places with and without a position, duplicates, and full, partial, missing and impossible dates.
- [ ] An expected-results file lists each photo's folder, name and values.
- [ ] The very large library has 200,000 photos in the database's form, with thumbnails, made in a few minutes and never committed.
- [ ] The same script gives the same files every time; no real person, photo or place of a real life is in them.

## Context

R2; Schema sections 6 and 7; Rules section 10.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: The small family
Files: `tests/photos/family.json` (what each photo contains, and where it should end), `tests/photo_family.py` (draws and writes them: Pillow, exiftool, FFmpeg, and a small DNG writer), `tests/photos/flat.heic`, `tests/photos/turned.heic` (drawn by the same script, kept because no HEIC writer can be relied on), `tests/conftest.py`, `tests/test_photo_family.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [ ] done

### T02: The very large library
Files: `tests/big_library.py` (a library of any size with its database, thumbnails and some originals; a command of its own), `tests/test_big_library.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.

### 2026-12-24
Waits for ticket 03 too: the very large library is written in the database's own form.
