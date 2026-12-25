---
id: 20261225-06-what-a-file-is-its-sound-and-its-tags
title: 'What a file is: its sound and its tags'
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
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

- [x] The kind is told by the sound inside, not by the ending.
- [x] The fingerprint is the same after every tag and cover was changed, in every format.
- [x] A protected file is recognized.
- [x] Every value of R6 is in its column from every kind of tag, with its source and what disagreed.
- [x] A buyer's name and account are never kept.

## Context

Requirements: D4, D13, D19; R6.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

Three layers: where things are in a file (`sound`, `mpeg`), what its tags say under their own names (`raw`), and what qaudio makes of that (`tags`, with `dates` and the guests of `names`).

tinytag joins tags that must stay apart: `ARTIST` with `ARTISTS`, `DATE` with `YEAR`, `COMMENT` with `DESCRIPTION`. An artist tagged by MusicBrainz Picard would become three. So ID3, MP4 and Vorbis tags are read here under their own names, which also gives the source of each value; tinytag reads WMA, the few fields of WAV and AIFF, and what the sound is like (length, rates, channels). D4 says so from now on.

### T01: What is inside, and its fingerprint

Files: `tools/qaudio/src/qaudio/sound.py`, `mpeg.py`, `tests/test_sound.py`

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: The tags under their own names

Files: `src/qaudio/raw.py`, `tests/test_raw.py`

Verify: as T01

- [x] done

### T03: What they mean

Files: `src/qaudio/tags.py`, `dates.py`, `names.py`, `ffmpeg.py`, `tests/test_tags.py`, `tests/test_dates.py`, the Rules (guests after `with`; MP4 in pieces), the Requirements (D4)

Verify: as T01

- [x] done

## Completion report

- **Outcome:** qaudio tells what sounds in a file by what is inside it, knows a recording by the bytes of its sound, recognizes a protected file, and reads every value of R6 from ID3 (2.2 to 2.4, and version 1), MP4, Vorbis, WMA, WAV and AIFF tags, each with the tag it came from and what disagreed. An episode's date and title are also read from the title and the file's name.
- **Files:** `tools/qaudio/src/qaudio/`: `sound.py`, `mpeg.py`, `raw.py`, `tags.py`, `dates.py`, `names.py`, `ffmpeg.py`, `data/genres.txt`; `tests/test_sound.py`, `test_raw.py`, `test_tags.py`, `test_dates.py`; the Rules, the Schema document, and D4 in the Requirements.
- **Errors:** tinytag joins tags that must stay apart, so qaudio reads ID3, MP4 and Vorbis tags itself; D4 says so now. The made family lacked the sorting names of ID3v2.3, which mutagen leaves out and other programs write; corrected.
- **Verify:** `python -m pytest -q tests`: 206 passed. `python -m mypy`: no issues in 22 files.

## Review

2026-12-25. **Verdict: minors only.**

- The fingerprint of every format was compared with that of the same sound made again without tags, and for MP3 and MP4 with bytes found in another way.
- 480 deliberately broken files were read without a failure.
- Minor: Monkey's Audio, Musepack and other rare formats are recognized by their beginning and read by FFmpeg; no test file of them could be made here.
- Minor: a file whose tags are APEv2 (some old MP3s) shows only its ID3 tags.

## Notes

Append-only running log. Each entry dated.
