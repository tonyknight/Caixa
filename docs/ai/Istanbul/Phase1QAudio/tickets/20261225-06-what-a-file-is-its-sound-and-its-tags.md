---
id: 20261225-06-what-a-file-is-its-sound-and-its-tags
title: 'What a file is: its sound and its tags'
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-02-made-up-sounds-a-small-family-and-a-very-large
- 20261225-03-purposes-the-database-and-settings
subtasks: []
---
## Description

What is inside a file, the fingerprint of its sound, whether it is protected, and everything its tags say.

## Acceptance criteria

- [ ] The kind is told by the sound inside, not by the ending.
- [ ] The fingerprint is the same after every tag and cover was changed, in every format.
- [ ] A protected file is recognized.
- [ ] Every value of R6 is in its column from every kind of tag, with its source and what disagreed.
- [ ] A buyer's name and account are never kept.

## Context

Requirements: D4, D13, D19; R6.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

Three layers: where things are in a file (`sound`, `mpeg`), what its tags say under their own names (`raw`), and what qaudio makes of that (`tags`, with `dates` and the guests of `names`).

tinytag joins tags that must stay apart: `ARTIST` with `ARTISTS`, `DATE` with `YEAR`, `COMMENT` with `DESCRIPTION`. An artist tagged by MusicBrainz Picard would become three. So ID3, MP4 and Vorbis tags are read here under their own names, which also gives the source of each value; tinytag reads WMA, the few fields of WAV and AIFF, and what the sound is like (length, rates, channels). D4 says so from now on.

### T01: What is inside, and its fingerprint

Files: `tools/qaudio/src/qaudio/sound.py`, `mpeg.py`, `tests/test_sound.py`

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: The tags under their own names

Files: `src/qaudio/raw.py`, `tests/test_raw.py`

Verify: as T01

- [ ] done

### T03: What they mean

Files: `src/qaudio/tags.py`, `dates.py`, `names.py`, `ffmpeg.py`, `tests/test_tags.py`, `tests/test_dates.py`, the Rules (guests after `with`; MP4 in pieces), the Requirements (D4)

Verify: as T01

- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
