---
id: 20261225-08-conversion-and-loudness
title: Conversion and loudness
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-07-import-copy-move-or-where-it-lies
subtasks: []
---
## Description

What browsers cannot play becomes FLAC or AAC; every recording's loudness is measured.

## Acceptance criteria

- [x] Every format of D12 is in the vault as its table says; FLAC has the same samples as its source.
- [x] Tags and covers are carried over, and the source's fingerprint is kept; its original stays.
- [x] In a folder used where it lies, what cannot be played gets a copy in `.qaudio/playable/`.
- [x] Loudness of recordings and albums is measured after the import, and goes on where it stopped.
- [x] Without FFmpeg, what is left out is said once.

## Context

Requirements: D5, D10, D12, D15.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

What browsers cannot play is made into what they can, by FFmpeg, in the workers that otherwise copy. FFmpeg gets no say over the tags: it knows few of MP4's and none of its free ones. qaudio writes them itself into the FLAC or M4A that comes out, every tag it read under the name the new container has for it, so that reading the new file gives the same values. The rows are then written from the new file.

The loudness of an album follows from the same 400 ms blocks as that of its songs. So each song is heard once, its blocks are counted by loudness, and the album's value is worked out from the counts of its songs.

### T01: Tags carried into FLAC and M4A

Files: `tools/qaudio/src/qaudio/carry.py`, `raw.py`, `tags.py`, `tests/test_carry.py`

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: Converting, in an import and beside a folder used where it lies

Files: `src/qaudio/convert.py`, `ffmpeg.py`, `importer.py`, `scan.py`, `playable.py`, `telling.py`, `tests/test_convert.py`, `tests/test_importer.py`

Verify: as T01

- [x] done

### T03: Loudness, and playing at an even one

Files: `src/qaudio/loudness.py`, `data/schema/1.sql`, `rows.py`, `index.py`, `cli.py`, `page/store.js`, `page/page.js`, `tests/test_loudness.py`, `tests/page/store.test.mjs`

Verify: as T01, and `node --test 'tests/page/*.test.mjs'`

- [x] done

## Completion report

- **Outcome:** What browsers cannot play is converted on its way in: Apple Lossless, WAV and AIFF to FLAC with the same samples, the rest to AAC, with all tags and the cover. A folder used where it lies gets playable copies in `.qaudio/playable/`. After an import each recording and album is heard once, and the page plays them at an even volume.
- **Files:** `carry.py`, `convert.py`, `playable.py`, `loudness.py`, `ffmpeg.py`, `importer.py`, `scan.py`, `rows.py`, `telling.py`, `cli.py`, `data/schema/1.sql` (`plays_as_it_is`, `loudness_measured_at` of albums), `page/store.js`, `page/queue.js`, `page/page.js`, the Rules and Schema documents, their tests.
- **Errors:** An album was not measured again when one of its songs got another sound; corrected, with a test.
- **Verify:** `pytest tests` 289 passed; `mypy` without complaint; page tests 29 and browser tests 12 passed.

## Review

2026-12-25. **Verdict: minors only.** Every file of the made-up family says the same in FLAC and in M4A as before, read by qaudio, and the fully tagged one by mutagen and FFmpeg too. Minor: what is kept of the peak is the loudest sample, not the true peak, which would have doubled the time of measuring; a decibel is kept in reserve instead, and the Rules say so. Chapters of audiobooks that have to be converted are lost.

## Notes

Append-only running log. Each entry dated.
