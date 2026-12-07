---
id: 20261207-03-a-kinder-reader-of-file-names-second-pass
title: A kinder reader of file names, second pass
type: feature
priority: medium
status: done
created: 2026-12-07
updated: 2026-12-07
closed: 2026-12-07
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

The maintainer ran a second search of a folder of leftovers (155 names, shapes only reproduced here, never the real names) and asked whether the reader of file names can do better. Compared with what it found: 74 names with any date (mostly only a year), 85 with an author, some wrong. Many names carry a date the reader missed, and some read an author or a subject wrongly.

## Acceptance criteria

- [ ] A month glued to a word or a year (`DetailedBillSep2022`, `Oct-2022`) is read as a month, and the words it was glued to become two words
- [ ] A year glued to the next word (`April 22, 2026BillSummary`) no longer loses the day
- [ ] All-digit dates with the year last (`04182024`, `12072025`) are read; one whose day and month could be either way is settled by what the folder's other names cannot be otherwise, or by a setting, and is left a year when nothing says
- [ ] A time stamp in a name (`2025_07_02_22_25_01`) is a date that says when the file was made: used when nothing better is there, kept out of the subject, never confident
- [ ] A bracket cut through a word (`(AB_2024_10)99-CONS`), a bracket that holds a year (`(Lisbon 2006)`), the same author written twice in different case, and a part after a dash that is an identifier are no longer read as authors, tags or subject
- [ ] A lone year stays in the subject when a finer date is found
- [ ] The strict import is unchanged

## Context

`caixa/library/names.py`, `caixa/library/propose.py`, `caixa/library/analyze.py`, `caixa/settings.py`; tickets 20261205-06 (the reader) and 20261206-03 (property evidence). The date a statement's name gives by month only cannot be a strict `(YYYY-MM)` (the strict import takes a year or a day), which is a decision for the maintainer.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: `names._dates` learns the forms above (a time stamp first, then ISO, then the all-digit and separated numeric forms with an optional `order`, then written months, including a month glued to the word before it, then a lone year only when no finer date was found); `read` takes the `order` and first takes a bracket cut through a word, and one that holds a label with a year, out of their brackets; authors written twice in different case are one and the duplicate leaves no trace; a part after a dash must look like a name. `date_order(names)` learns `mdy` or `dmy` from the names that cannot be read the other way (at least three, nine in ten agreeing). `propose.compose` treats a time stamp like a creation date (never confident). `analyze` learns the folder's order from all the names of the folder, or takes the new setting `documents.date_order` (`auto`, `mdy`, `dmy`).

### T01: the reader
Files: `caixa/library/names.py`, `tests/test_library_names.py`
Verify: `python -m pytest tests/test_library_names.py tests/test_organized_names.py -q`
- [ ] todo
- [x] done
### T02: time stamps, the folder's order and the setting
Files: `caixa/library/propose.py`, `caixa/library/analyze.py`, `caixa/settings.py`, `tests/test_library_propose.py`, `tests/test_library_analyze.py`, `docs/Documentation/Collector.md`
Verify: `python -m pytest tests/test_library_propose.py tests/test_library_analyze.py -q`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** On the maintainer's list (155 names) the reader now finds a day in 67, a month in 37 and a year in 3 (it found a date of any kind in 74, mostly a year only), and 26 of the days are time stamps, kept apart as weak. New: a month glued to a word or a year (`DetailedBillSep2022`, `Oct-2022`, with `Detailed Bill` as the subject); a year glued to the next word (`April 22, 2026BillSummary` keeps its day); all-digit dates with the year last (`04182024`), whose ambiguous cases (`10112024`, `12072025`) are settled by what the folder's other names cannot be otherwise (`date_order`: at least three, nine in ten agreeing; here month first) or by the new setting `documents.date_order`, and left a year when nothing says; time stamps (`2025_07_02_22_25_01`, `20250702_222501`) as a date for when the file was made, out of the subject, never confident; a bracket cut through a word (`(AB_2024_10)99-CONS`) and a bracket holding a year (`(Lisbon 2006)`) are no longer authors; the same author written twice in different case is one and leaves no trace; a part after a dash that is an identifier is no author (`Izzy - pygy6-116_japan_...`); a lone year stays in the subject when a finer date is found (the tax year in `MS_2024_1099...20250204`).
- **Files:** `caixa/library/names.py`, `propose.py`, `analyze.py`, `caixa/settings.py`, `docs/Documentation/Collector.md`, `tests/test_library_names.py`, `test_library_propose.py`, `test_library_analyze.py`
- **Errors:** the tests use the shapes of the maintainer's names with invented providers and numbers, never the names themselves (no real personal data in the repository). Not changed, on purpose: a name that gives only a month still proposes its year, because the strict import takes `(YYYY)` or a full day (37 of the 155 are of this kind: the telephone and payment statements); the maintainer decides whether `(YYYY-MM)` should be accepted. Names with no date at all (about 50, such as `Vet Specialist Report.pdf`) need the pages or the model.
- **Verify:** `python -m pytest -q` (2652 passed) and `cd web && npx vitest run` (401 passed) green at close.

## Notes

Append-only running log. Each entry dated.
