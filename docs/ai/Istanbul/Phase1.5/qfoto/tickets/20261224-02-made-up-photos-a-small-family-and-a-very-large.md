---
id: 20261224-02-made-up-photos-a-small-family-and-a-very-large
title: 'Made-up photos: a small family and a very large library'
type: feature
priority: high
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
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

- [x] The small family has JPEG, HEIC, PNG, WebP, GIF, TIFF and RAW files, and videos; what the container cannot make is said, and how it is stood in for.
- [x] Between them they hold all 67 tags in EXIF, IPTC and XMP, sidecars, nested tags in every scheme, conflicting captions, a named face at each of the eight orientations, places with and without a position, duplicates, and full, partial, missing and impossible dates.
- [x] An expected-results file lists each photo's folder, name and values.
- [x] The very large library has 200,000 photos in the database's form, with thumbnails, made in a few minutes and never committed.
- [x] The same script gives the same files every time; no real person, photo or place of a real life is in them.

## Context

R2; Schema sections 6 and 7; Rules section 10.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The small family
Files: `tests/photos/family.json` (what each photo contains, and where it should end), `tests/photo_family.py` (draws and writes them: Pillow, exiftool, FFmpeg, and a small DNG writer), `tests/photos/flat.heic`, `tests/photos/turned.heic` (drawn by the same script, kept because no HEIC writer can be relied on), `tests/conftest.py`, `tests/test_photo_family.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: The very large library
Files: `tests/big_library.py` (a library of any size with its database, thumbnails and some originals; a command of its own), `tests/test_big_library.py`.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** `tests/photos/family.json` lists 57 made-up files, what each says, and where it must end; `tests/photo_family.py` draws them in about 2 s: JPEG, HEIC (one turned as phones turn them), PNG, WebP, GIF, TIFF, camera RAW (DNG, with and without a full-size JPEG inside, and one beside its JPEG) and videos. One photo has all 67 tags. The same face is in the same place at all eight orientations. `tests/big_library.py` makes a library of any size: 200,000 photos in 69 s, 297 MB on disk because the drawn pictures are linked.
- **Files:** `tests/photos/family.json`, `flat.heic`, `turned.heic`, `tests/photo_family.py`, `tests/big_library.py`, `tests/conftest.py`, `tests/test_photo_family.py`, `tests/test_big_library.py`.
- **Errors:** the HEIC writer drops the turn phones put in the file, so the script writes that property itself; without it, the family would have hidden the very case that goes wrong with real phones.
- **Verify:** `python -m pytest -q tests`: 55 passed; `python -m mypy`: no issues.

## Review

2026-12-24, in session. **Verdict: clean, two minors.**

- *Minor:* the two HEIC pictures are kept in the repository (19 KB, drawn by the script), because writing HEIC needs an encoder few computers have.
- *Minor:* the only RAW format made is DNG. CR2, CR3, NEF and ARW cannot be made here; the maintainer's trial with real photos is their test.

## Notes

Append-only running log. Each entry dated.

### 2026-12-24
Waits for ticket 03 too: the very large library is written in the database's own form.
