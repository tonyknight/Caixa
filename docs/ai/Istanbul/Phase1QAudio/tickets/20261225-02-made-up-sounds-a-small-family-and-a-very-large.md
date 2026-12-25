---
id: 20261225-02-made-up-sounds-a-small-family-and-a-very-large
title: 'Made-up sounds: a small family and a very large vault'
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-01-a-place-of-its-own-for-qaudio
subtasks: []
---
## Description

What every other ticket is tested with: invented artists, made-up sounds.

## Acceptance criteria

- [x] A script makes the small family of R2, the same on every run, with what each file should give written beside it.
- [x] Radio episodes with their dates in a tag, a title, a file's name, and nowhere.
- [x] A vault of 100,000 recordings of 5,000 artists is made on demand in about a minute.
- [x] Every artist, show, song and person is invented.

## Context

Requirements: R2.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

Sounds, artists and shows that nobody owns, with what qaudio should make of each written beside it.

### T01: The small family

Files: `tools/qaudio/tests/audio_family.py`, `tests/conftest.py`, `tests/test_family.py`

A music folder and a radio folder: every format of D12, every kind of tag, and what goes wrong. Each file with the values it gives and its place in the vault. Tones from FFmpeg, tags from mutagen.

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests`

- [x] done

### T02: The very large vault

Files: `tests/large_vault.py`, `tests/test_family.py`

100,000 recordings of 5,000 artists, written straight into the database; a few sound files, linked under every name.

Verify: as T01; made on demand in about a minute

- [x] done

## Completion report

- **Outcome:** a script makes a music folder (32 files) and a radio folder (9): MP3 with ID3v1, 2.2, 2.3 and 2.4, AAC, Apple Lossless, FLAC, WAV, AIFF, WMA, Ogg Vorbis, Opus, WavPack and bare AAC; one album that says everything in every kind of tag; many artists, two discs, guests, three spellings of one band; nonsense values, a buyer's name, a protected song, the same sound twice; episodes with their dates in a tag, a title, a file's name, and nowhere. Beside each stand the values it should give and its place in a vault. They are the same on every run, made in under two seconds. A vault of 100,000 recordings of 5,000 artists is made in 12 seconds.
- **Files:** `tools/qaudio/tests/` (`audio_family.py`, `large_vault.py`, `conftest.py`, `test_family.py`).
- **Errors:** the large vault first had 52 recordings too few, from rounding.
- **Verify:** qaudio's tests 58 passed.

## Review

2026-12-25, in session. **Verdict: minors only.**

Minor: the made-up sources of R2 come with ticket 15, which they are for.

## Notes

Append-only running log. Each entry dated.
