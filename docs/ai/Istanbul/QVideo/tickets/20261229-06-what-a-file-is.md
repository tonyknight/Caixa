---
id: 20261229-06-what-a-file-is
title: What a file is
type: feature
priority: high
status: done
created: 2026-12-29
updated: 2026-12-29
closed: 2026-12-29
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

What is inside a file, its fingerprint, which browsers play it, whether it is protected, and what is written in it.

## Acceptance criteria

- [x] Kind, picture, sound, length and size of every made-up video are read.
- [x] A corrected date or tag in an MP4 or MOV does not change its fingerprint; a changed picture does.
- [x] Date with time zone, people, keywords, place, camera and title are read as qfoto reads them.
- [x] A protected file is recognized, and what a shop wrote about the buyer is never kept.

## Context

Requirements: D4, D11, D14, D15, D22.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

exiftool is only asked for the tags of the Schema, section 5, so what a shop wrote about a buyer is never even read. Threads are enough: FFmpeg and exiftool are programs of their own, and hashing lets others work meanwhile.

### T01: What is inside

Files: ['tools/qvideo/src/qvideo/film.py', 'tools/qvideo/src/qvideo/ffmpeg.py', 'tools/qvideo/tests/test_film.py']

Container, picture, sound, length, size as it is shown, pictures a second; which browsers play it (Rules, 10); whether it is protected, or breaks off. What is no video is None.

Verify: python -m pytest -q tests/test_film.py

- [x] done

### T02: Its fingerprint

Files: ['tools/qvideo/src/qvideo/film.py']

The media data of MP4 and MOV, the whole of anything else (Rules, 3); read once together with that of the file.

Verify: python -m pytest -q tests/test_film.py

- [x] done

### T03: What is written in it

Files: ['tools/qvideo/src/qvideo/exiftool.py', 'tools/qvideo/src/qvideo/metadata.py', 'tools/qvideo/src/qvideo/dates.py', 'tools/qvideo/src/qvideo/nested.py', 'tools/qvideo/src/qvideo/data/sources.json', 'tools/qvideo/tests/test_metadata.py']

Every value with its source, in the order of the Schema, the XMP file beside it first. The dates, people and nested tags as qfoto reads them.

Verify: python -m pytest -q tests/test_metadata.py

- [x] done

## Completion report

- **Outcome:** qvideo knows what is inside a file (kind, picture, sound, length, size as it is shown), which browsers play it, whether it is protected or breaks off, and its fingerprint, which a corrected date or tag does not change. What is written in it is read in the order of the Schema: date with its time zone, people, nested tags, keywords, place, camera, title, stars. Only those tags are asked for, so nothing about a buyer is ever read.
- **Files:** `tools/qvideo/src/qvideo/film.py`, `ffmpeg.py`, `exiftool.py`, `metadata.py`, `dates.py`, `nested.py`, `data/sources.json`, `tests/test_film.py`, `tests/test_metadata.py`
- **Errors:** none
- **Verify:** `python -m pytest -q tests`: 139 passed; `mypy` no issues

## Review

2026-12-29, in session. **Verdict: clean.** A file that ends in `.ts`, `.mts` or `.mod` counts only when it begins as a video, as programs and songs end so too. One of which more than a tenth of the media data is missing is left, with that reason.

## Notes

Append-only running log. Each entry dated.
