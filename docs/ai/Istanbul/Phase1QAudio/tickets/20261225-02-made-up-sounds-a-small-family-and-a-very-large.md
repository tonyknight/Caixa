---
id: 20261225-02-made-up-sounds-a-small-family-and-a-very-large
title: 'Made-up sounds: a small family and a very large vault'
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-01-a-place-of-its-own-for-qaudio
subtasks: []
---
## Description

What every other ticket is tested with: invented artists, made-up sounds.

## Acceptance criteria

- [ ] A script makes the small family of R2, the same on every run, with what each file should give written beside it.
- [ ] Radio episodes with their dates in a tag, a title, a file's name, and nowhere.
- [ ] A vault of 100,000 recordings of 5,000 artists is made on demand in about a minute.
- [ ] Every artist, show, song and person is invented.

## Context

Requirements: R2.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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

- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
