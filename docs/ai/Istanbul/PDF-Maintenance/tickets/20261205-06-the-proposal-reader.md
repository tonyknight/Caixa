---
id: 20261205-06-the-proposal-reader
title: The proposal reader
type: feature
priority: medium
status: done
created: 2026-12-05
updated: 2026-12-05
closed: 2026-12-05
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

A kinder filename reader used to *propose* names for leftovers (never by the strict import): more date forms, a `(Author)` and `[Tag]` read from any name, authors matched against identities and aliases. Requirement R9.

## Acceptance criteria

- [ ] Dates: `12-03-2024`, `03-12-2024`, `12.03.2024`, `March 12, 2024`, `12 March 2024`, `20240312`, `2024_03_12`, `2024-03`, `2022` are read with their precision; an ambiguous day/month is flagged, not guessed
- [ ] `(Author)` and `[Tag]` are read from any position in the name; copy numbers and month names are not authors
- [ ] An author is matched to an identity by name or alias (accents and case aside); the result says where each part came from
- [ ] `organized.read_strict` and the organized import are unchanged (their tests pass)

## Context

Requirements R9; `caixa/documents/evidence.py` (`read_filename`, `_dates_in_name`), `organized.py`, `caixa/documents/people.py::match`. The 2026-12-04 table of names that failed.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: `caixa/library/names.py` reads a file name kindly, to *propose* a name, and is never used by the strict import (`organized.read_strict` and the import do not change). `read(name, identities)` returns a `Reading`: the best `date` and its precision (day over month over year, the first in the name when equal) with every date found and where each came from; `ambiguous` candidates when a day and month cannot be told (`03-12-2024`: the year stands, both days are listed, nothing is guessed); the `authors` found (in brackets, an identity named anywhere in the name, or after a dash) with the identity each is, the best `author` being an identity first, then the last in brackets, then the dash form; the `tags` in square brackets; the `subject` left; a trailing copy number; and `sources`, one line for each part saying what it was read from. Dates read: ISO with `-`, `_` or `.`; compact `YYYYMMDD`; `DD-MM-YYYY` and `MM-DD-YYYY` with `-`, `_` or `.` (settled when one number is over 12); written months in English and Portuguese with the day before or after (`March 12, 2024`, `12 March 2024`, `12 de março de 2024`); `YYYY-MM`; a lone year. `identity_names(box)` is the map of every identity's name and aliases (folded) to the identity's own name, a name two identities share left out.

### T01: dates
Files: `caixa/library/names.py` (new), `tests/test_library_names.py` (new)
Verify: `python -m pytest tests/test_library_names.py -q -k date`
- [ ] todo
- [x] done
### T02: authors, tags, subject and the identities
Files: `caixa/library/names.py`, `tests/test_library_names.py`
Verify: `python -m pytest tests/test_library_names.py -q`
- [ ] todo
- [x] done
### T03: the strict import is unchanged
Files: `tests/test_library_names.py`
Verify: `python -m pytest tests/test_library_names.py tests/test_organized_names.py tests/test_organized_import.py tests/test_documents_named_import.py tests/test_documents_evidence.py -q`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `caixa/library/names.py`: `read(name, identities)` reads a file name kindly for *proposals* and says where each part came from (`sources`). Dates: ISO with `-`, `_` or `.`, compact `YYYYMMDD`, `DD-MM-YYYY` and `MM-DD-YYYY` (settled when one number is over 12; otherwise `ambiguous`: the year stands and both days are listed, nothing is guessed), written months in English and Portuguese with the day before or after, `YYYY-MM`, a lone year; an impossible date leaves only its year; the most precise date is proposed. Authors: in brackets (whether or not an identity has that name; an identity's name or alias, accents aside, gives the identity's own name and is preferred, then the last in brackets), an identity named anywhere in the name (with `-` and `_` as spaces), and after a dash (the weakest); a month, number or copy number in brackets is no author. Tags from any `[…]`, `[(Name)]` being `Name`, each once; the subject left; a trailing copy number. `identity_names(box)` maps every identity's name and alias (folded) to the identity's own name, leaving out a name two identities share. The strict import and `organized.read_strict` are unchanged (their tests pass, and a test shows what the strict one still refuses).
- **Files:** `caixa/library/names.py` (new), `tests/test_library_names.py` (new), `docs/Documentation/Collector.md`
- **Errors:** none unexpected; an alias shorter than three letters (Zé) had to be accepted in brackets when it names an identity.
- **Verify:** `python -m pytest tests/test_library_names.py tests/test_organized_names.py tests/test_organized_import.py tests/test_documents_named_import.py tests/test_documents_evidence.py -q` (184 passed); the whole suite before the ticket was closed

## Notes

Append-only running log. Each entry dated.

### 2026-12-05
Full Python suite (2506 passed) and web suite (351 passed) green at close.
