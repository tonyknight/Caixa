---
id: 20261225-08-conversion-and-loudness
title: Conversion and loudness
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-07-import-copy-move-or-where-it-lies
subtasks: []
---
## Description

What browsers cannot play becomes FLAC or AAC; every recording's loudness is measured.

## Acceptance criteria

- [ ] Every format of D12 is in the vault as its table says; FLAC has the same samples as its source.
- [ ] Tags and covers are carried over, and the source's fingerprint is kept; its original stays.
- [ ] In a folder used where it lies, what cannot be played gets a copy in `.qaudio/playable/`.
- [ ] Loudness of recordings and albums is measured after the import, and goes on where it stopped.
- [ ] Without FFmpeg, what is left out is said once.

## Context

Requirements: D5, D10, D12, D15.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

What browsers cannot play is made into what they can, by FFmpeg, in the workers that otherwise copy. FFmpeg gets no say over the tags: it knows few of MP4's and none of its free ones. qaudio writes them itself into the FLAC or M4A that comes out, every tag it read under the name the new container has for it, so that reading the new file gives the same values. The rows are then written from the new file.

The loudness of an album follows from the same 400 ms blocks as that of its songs. So each song is heard once, its blocks are counted by loudness, and the album's value is worked out from the counts of its songs.

### T01: Tags carried into FLAC and M4A

Files: `tools/qaudio/src/qaudio/carry.py`, `raw.py`, `tags.py`, `tests/test_carry.py`

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: Converting, in an import and beside a folder used where it lies

Files: `src/qaudio/convert.py`, `ffmpeg.py`, `importer.py`, `scan.py`, `playable.py`, `telling.py`, `tests/test_convert.py`, `tests/test_importer.py`

Verify: as T01

- [ ] done

### T03: Loudness, and playing at an even one

Files: `src/qaudio/loudness.py`, `data/schema/1.sql`, `rows.py`, `index.py`, `cli.py`, `page/store.js`, `page/page.js`, `tests/test_loudness.py`, `tests/page/store.test.mjs`

Verify: as T01, and `node --test 'tests/page/*.test.mjs'`

- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
