---
id: 20261210-05-filing-pictures-and-videos
title: Filing pictures and videos
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: 'Filing: one copy, JPEG, date and place inside, thumbnails, workers'
parent:
depends_on:
- 20261210-03-the-shape-and-the-facebook-reader
- 20261210-04-the-instagram-reader
subtasks: []
plan_status: done
---
## Description

Filing pictures and videos (R3): the date (D7, always the post's), name and folder (D8), JPEG
conversion, `DateTimeOriginal` and GPS written inside, one copy per SHA-256, Timeline, Videos,
thumbnails in `.data/social/`, shared out to workers. `caixa doctor` names exiftool and pillow-heif.

## Acceptance criteria

- [x] Each picture is filed once at `Social/<Platform>/Photos/<Album>/(YYYY-MM-DD) HH-MM-SS.<ext>` (videos `Social/<Platform>/Videos/`), same-second names numbered; album folders named as the platform shows them, safe on every file system, clashes told apart by year.
- [x] The date is the post's (the earliest post, when several); a picture in no post takes its `creation_timestamp`; it is written as `DateTimeOriginal`, replacing any in the file.
- [x] GPS written when the export has it; no IP address written anywhere.
- [x] HEIC, PNG and WebP become JPEG (quality 85) and only the JPEG is kept; JPEG, GIF, AVIF kept as they are; videos get their date where exiftool can write it.
- [x] The same picture in a post and an album is one file; filing again changes nothing.
- [x] Thumbnails (about 480 px JPEG) in `.data/social/`, written only when missing or changed.
- [x] Work shared out with `caixa.parallel.in_parallel` to the Workers setting; moves and database writes on one thread.
- [x] Without exiftool or HEIC support: filed anyway, the gap reported, completed by importing again later. `caixa doctor` lists both.

## Context

R3, D6–D8. `tools/chattr/src/chattr/filing.py` (`_to_jpeg`, `_date_jpeg`: to be made public or wrapped), `caixa/parallel.py`, `caixa/diagnostics.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: Where each picture goes, and its name
Files: `caixa/social/filing.py` (new: the platform's folder (`Social/Facebook`, `Social/Instagram`); each album's folder, named as the platform shows it and made safe (`chattr.attachment_manager.safe_name`), two of one name told apart by their year, a folder already given to an album kept; a picture's local date and time (the computer's time zone, as the owner lives it; the offset is kept), its name `(YYYY-MM-DD) HH-MM-SS`), `tests/test_social_filing.py` (new).
Notes: the file's date is the post's (D7) in the computer's local time; the offset goes into `OffsetTimeOriginal` beside `DateTimeOriginal`, and later into the item's `tz_offset_minutes`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_filing.py`
- [x] done

### T02: Filing: conversion, date and place inside, one copy, thumbnails, workers
Files: `caixa/social/filing.py` (`file_export`: each picture and video processed on the workers into a staging folder under `.caixa/work/social/`: hashed; HEIC, PNG and WebP as JPEG (quality 85, white behind transparency; an animated picture kept as it is); `DateTimeOriginal`, `OffsetTimeOriginal` and GPS written (into a new JPEG or a JPEG with no EXIF by Pillow; otherwise with exiftool; videos' `CreateDate` with exiftool); a thumbnail in `.data/social/` (about 480 px; a video's first frame with ffmpeg), only when missing; then moved into place on one thread, same-second names numbered; a picture already filed (by SHA-256) is not filed again; what could not be done is counted), `caixa/diagnostics.py` (exiftool's purpose; HEIC support), `tests/test_social_filing.py`, `tests/test_diagnostics.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_filing.py tests/test_diagnostics.py tests/test_social_model.py tests/test_social_facebook.py tests/test_social_instagram.py`
- [x] done

## Completion report

- **Outcome:** `caixa/social/filing.py` files every picture and video of an export once: `Social/<Platform>/Photos/<Album>/(YYYY-MM-DD) HH-MM-SS.<ext>` and `Social/<Platform>/Videos/…`, albums named as the platform shows them (two *Summer*s by year), Timeline for the rest; HEIC, PNG, WebP as JPEG; the post's date (D7) with its offset and the place (its own, else its post's) written inside, never an IP; thumbnails in `.data/social/<platform>/`; prepared on the workers, moved on one thread in date and post order; filing again reuses everything; without exiftool the pictures are still filed and the gap counted. `caixa doctor` names HEIC support and what exiftool is for.
- **Files:** `caixa/social/filing.py` (new), `caixa/diagnostics.py`, `tests/test_social_filing.py` (new, 15 tests), `tests/test_diagnostics.py` (1 test).
- **Errors:** Three test mistakes, fixed in the tests: a video's date shown by exiftool in the machine's zone (now compared in UTC); sorted names put " 2.jpg" before ".jpg"; EXIF's own longitude is unsigned (the test now reads exiftool's signed composite). Same-second numbering first followed the pictures' ids; it now follows the post's order. exiftool and ffmpeg are installed in the container, so the metadata and video thumbnail tests ran for real.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_filing.py tests/test_diagnostics.py tests/test_social_model.py tests/test_social_facebook.py tests/test_social_instagram.py`: 51 passed. mypy: 41, unchanged.

## Review

2026-12-10, in session. **Verdict: clean, one minor.** Every acceptance criterion has a test (one copy, names, folders, conversions, date and GPS inside for JPEG, HEIC-as-JPEG, AVIF and GIF, video date, no IP, thumbnails, export untouched, filing again, one vs four workers, no exiftool, Instagram's albums). Red then green for both tasks; files are the plan's.

- *Minor:* a file's local time uses the computer's time zone (the owner's), as the plan says; a picture posted while travelling is named in home time. Facebook's export has no time zone of its own to do better.

## Notes

Append-only running log. Each entry dated.
