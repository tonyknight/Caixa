---
id: 20261225-09-names-brought-together
title: Names brought together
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

One artist, however written; guests; and the owner's own answers.

## Acceptance criteria

- [x] The same but for capitals, accents, signs, spaces or `The` is one name; so is the same MusicBrainz number.
- [x] Guests are found in the artist and in the title; `&`, `,` and `/` never cut a name.
- [x] What is only probably one is listed, and the answers in `names.yaml` are followed.
- [x] The name shown is the one written most.

## Context

Requirements: D20 to D22, D35.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

Names are compared, and guests found, since ticket 6; an import brings together what is written alike since ticket 7. What is missing are the owner's answers, the same MusicBrainz number under two names that are both there already, and the list of what is only probably one.

An answer changes who made a song, and with that which songs are one album. So qaudio does not patch the database: it brings the rows of the names together or apart, and marks the recordings concerned, and everything else on their albums, to be read again. They have the number 0 as the version of their reader, so that this survives being stopped, and the scan reads them as it reads any file that changed.

### T01: What the owner says in `names.yaml`

Files: `tools/qaudio/src/qaudio/answers.py`, `everyone.py`, `filing.py`, `tests/test_answers.py`

Verify: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: Names brought together and apart in a vault; what is probably one

Files: `src/qaudio/bring.py`, `rows.py`, `scan.py`, `importer.py`, `data/schema/1.sql`, `cli.py`, `telling.py`, the Rules and the Schema, `tests/test_bring.py`

Verify: as T01

- [x] done

## Completion report

- **Outcome:** One artist is one, however written: by the same letters, by the same MusicBrainz number (also when the two were in the vault before), or by the owner's word in `.qaudio/names.yaml`: `same`, `different`, `several`, `links`. An answer is followed at the next import or scan, and can be taken back; the albums follow, and no file moves for it. What is only probably one is listed, and `qaudio names` goes through it with one key for each answer.
- **Files:** new `answers.py`, `bring.py`; changed `everyone.py`, `filing.py` (`meet` before `plan`), `importer.py`, `scan.py`, `rows.py`, `vault.py`, `cli.py`, `telling.py`, `1.sql` (`names_said`), the Schema and the Rules.
- **Errors:** Comparing 20,000 names took 34 seconds at first; by what they have in common without one letter it takes under 3.
- **Verify:** `python -m pytest -q tests`: 308 passed; `python -m mypy`: no issues in 39 files.

## Review

2026-12-25. **Verdict: minors only.** Read against D20 to D22 and D35 and the Rules, section 6. An answer changes the rows of the names in one transaction and marks the songs to be read again in the database itself, so stopping in between loses nothing. Minor: a comment written by hand in `names.yaml` is lost when `qaudio names` writes an answer there; the file says so in its first line.

## Notes

Append-only running log. Each entry dated.
