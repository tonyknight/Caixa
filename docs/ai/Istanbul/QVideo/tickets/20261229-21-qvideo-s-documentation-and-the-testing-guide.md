---
id: 20261229-21-qvideo-s-documentation-and-the-testing-guide
title: qvideo's documentation and the testing guide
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

What a person, an heir and another program need to know.

## Acceptance criteria

- [x] A README, the note for an heir, how names are read with examples, and "Using qvideo from another program".
- [x] A testing guide for the maintainer's real videos.
- [x] The commands in the documents were run.

## Context

Requirements: R24.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

What a person, an heir and another program need to know (R24). The note for an heir (data/README.txt, ticket 8), the Rules and Using qvideo from another program (ticket 19) are there; what is missing is the README, a way to install it, and the guide for real videos. Every command and every search in the README is run or read by a test.

### T01: The README, and a way to install it

Files: tools/qvideo/README.md, tools/qvideo/tools/install.sh, tools/qvideo/docs/artist.jpg, tools/qvideo/docs/year.jpg, tools/qvideo/tests/test_documents.py

What qvideo is, installing, the first vault, how names are read with examples, the pages and keys, with and without the service, searching, playlists, people, texts and pictures, keeping in step, what is where, what it does with files. Two pictures of made-up videos. Tests: each command is one qvideo has, each search can be read and every field is there, the examples of names, playlists, tags and a text work.

Verify: cd tools/qvideo && python -m pytest -q tests/test_documents.py && ./tools/install.sh --dry-run

- [x] done

### T02: The testing guide

Files: docs/ai/Istanbul/QVideo/(2026-12-29) QVideo Testing guide.md

What the maintainer tries by hand with real videos: names, home videos and their tags, Safari and Firefox with tests/kinds_page.py, the real sources.

Verify: bora dev lint Istanbul/QVideo

- [x] done

## Completion report

- **Outcome:** qvideo has a README with two pictures of made-up videos, its own way to install it (tools/install.sh, with FFmpeg and exiftool), and a guide for trying it on real videos in nine steps. The note for an heir, the Rules and Using qvideo from another program were there already.
- **Files:** tools/qvideo/README.md, tools/install.sh, docs/artist.jpg, docs/year.jpg, tests/test_documents.py; (2026-12-29) QVideo Testing guide.md
- **Errors:** None.
- **Verify:** test_documents.py: 8 passed. It gives every command to the parser, reads every search and finds each field among them, imports a film under each name in the README and compares artist, title, year, day, time and tags, and tries the examples of a playlist, a query, a text and the answers about tags. install.sh --dry-run ran.

## Review

Clean. The part of the testing guide about Caixa follows with ticket 34.

## Notes

Append-only running log. Each entry dated.
