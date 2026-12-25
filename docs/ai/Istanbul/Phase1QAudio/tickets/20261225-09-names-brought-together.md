---
id: 20261225-09-names-brought-together
title: Names brought together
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

One artist, however written; guests; and the owner's own answers.

## Acceptance criteria

- [ ] The same but for capitals, accents, signs, spaces or `The` is one name; so is the same MusicBrainz number.
- [ ] Guests are found in the artist and in the title; `&`, `,` and `/` never cut a name.
- [ ] What is only probably one is listed, and the answers in `names.yaml` are followed.
- [ ] The name shown is the one written most.

## Context

Requirements: D20 to D22, D35.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

Names are compared, and guests found, since ticket 6; an import brings together what is written alike since ticket 7. What is missing are the owner's answers, the same MusicBrainz number under two names that are both there already, and the list of what is only probably one.

An answer changes who made a song, and with that which songs are one album. So qaudio does not patch the database: it brings the rows of the names together or apart, and marks the recordings concerned, and everything else on their albums, to be read again. They have the number 0 as the version of their reader, so that this survives being stopped, and the scan reads them as it reads any file that changed.

### T01: What the owner says in `names.yaml`

Files: `tools/qaudio/src/qaudio/answers.py`, `everyone.py`, `filing.py`, `tests/test_answers.py`

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: Names brought together and apart in a vault; what is probably one

Files: `src/qaudio/bring.py`, `rows.py`, `scan.py`, `importer.py`, `data/schema/1.sql`, `cli.py`, `telling.py`, the Rules and the Schema, `tests/test_bring.py`

Verify: as T01

- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
