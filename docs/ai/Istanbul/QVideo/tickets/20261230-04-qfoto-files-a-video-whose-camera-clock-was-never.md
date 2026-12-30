---
id: 20261230-04-qfoto-files-a-video-whose-camera-clock-was-never
title: qfoto files a video whose camera clock was never set under 1904
type: bug
priority: low
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Fixes backlog bug QVideo-b4.

The date in such a video (QuickTime CreateDate) is zero, and exiftool gives it as 1 January 1904. qfoto takes that as the date: the video goes to 1904/1 - January and is named (1904-01-01) 00-00-00, where Undated would be right. qvideo does not believe a camera date before 1970; the same check in tools/qfoto/src/qfoto/metadata.py would do. Videos that are filed so already would need a scan that reads them again. When such a video moves to the home videos it takes that name, and so that date, with it.

## Acceptance criteria

- [x] A new video whose clock was never set goes to Undated, with the name it came with.
- [x] One that is filed under 1904 already goes to Undated at the next scan, with the name it had when it came in, where a log still says it.
- [x] Nothing else moves: not a photo, not a film that somebody dated 1904 or later on purpose, and nothing in a library that is used where it lies.
- [x] Moved to the home videos from Caixa, such a video has no date there either.

## Implementation plan

Status: done
Current task: 

The clock of a video counts from the beginning of 1904. A date in that year from QuickTime:CreateDate is no date. A later year may be meant, as with an old film that somebody dated, so the check is narrower than in qvideo.

### T01: No date from a clock that was never set

Files: tools/qfoto/src/qfoto/metadata.py, tests/test_metadata.py, the Rules and the Schema with their twins

A year up to 1904 from that tag is passed over, and the next source is asked.

Verify: python -m pytest -q tests/test_metadata.py in tools/qfoto

- [x] done

### T02: Those that are filed so already

Files: tools/qfoto/src/qfoto/scan.py, log.py, tests/test_scan.py

A scan reads only these again and files them in Undated.

Verify: python -m pytest -q tests/test_scan.py in tools/qfoto

- [x] done

### T03: On the way to the home videos

Files: caixa/photos/videos.py, tests/test_photos_videos.py

When the library has such videos, a scan goes before the move.

Verify: python -m pytest -q tests/test_photos_videos.py

- [x] done

## Completion report

- **Outcome:** A video whose clock was never set has no date: a new one goes to Undated. One that an earlier qfoto filed under 1904 goes there at the next scan, or to the next date it has, under the name it came with, as far as a log still says it. The move of the videos to Video in Caixa does that scan first when it is needed.
- **Files:** tools/qfoto/src/qfoto/metadata.py, scan.py, log.py, cli.py; caixa/photos/videos.py; the Rules and the Schema of qfoto with their twins; tests/test_scan.py, test_metadata.py, tests/test_photos_videos.py
- **Errors:** The folder that such a video left stayed behind empty; it goes now.
- **Verify:** Six new tests, which failed before; qfoto: test_scan, test_metadata, test_documents, test_cli, test_live, test_rebuild passed; test_photos_videos 24 passed; mypy clean.

## Review

Clean. Narrower than qvideo on purpose: only a date in 1904 from that clock is passed over, as an old film may have been given a date before 1970.

## Notes

Append-only running log. Each entry dated.
