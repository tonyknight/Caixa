---
id: 20261207-04-month-only-names-accept-yyyy-mm-and-complete-a
title: 'Month-only names: accept (YYYY-MM) and complete a month name to its first
  day'
type: feature
priority: medium
status: in-progress
created: 2026-12-07
updated: 2026-12-07
closed:
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

The maintainer's decision (2026-12-07): a name that gives only a month is a date, not just a year. Of the 155 names in the second search, 37 (telephone and payment statements) give a month only, and the strict import refused `(YYYY-MM)`, so they could only be proposed as a year. Two changes: the strict import accepts `(YYYY-MM)` (the box already stores a date at month precision), and a month in a file name (`DetailedBillSep2022`, `Oct-2022`, `2023-05`) is completed to the first day of that month when a name is proposed: `DetailedBillSep2022 (Tmobile) [Statement].pdf` becomes `(2022-09-01) Detailed Bill (Tmobile) [Statement].pdf`.

## Acceptance criteria

- [ ] A file named `(YYYY-MM) Subject (Author)` is ready for the strict import (scan, organized import, the window's own check), is filed by its name, and is stored with the date at month precision
- [ ] The reasons a name is refused no longer list `(YYYY-MM)`; a month that is not one (`(2024-13)`) is still "not a real date"
- [ ] A month written in a file name (`DetailedBillSep2022`, `DetailedBillNov2022`, `SummaryBillMay2026`, `Oct-2022`, `2023-05`) proposes the first day of that month: `(2022-09-01) Detailed Bill (Tmobile) [Statement]`, `(2022-11-01) …`, `(2026-05-01) Summary Bill (Tmobile) [Statement]`
- [ ] The proposal says in its evidence that the name gives a month and the 1st stands for the day, and counts as a full day for how sure it is (an identity of the box makes it 0.9, ticked)
- [ ] A name that is ambiguous (day and month either way) and a lone year behave as before
- [ ] A full day found on the pages no longer replaces the first of a month the name gives

## Context

`caixa/documents/organized.py` (`read_strict`), `caixa/collectors/pdfImport.py`, `caixa/library/propose.py`, `caixa/library/names.py`, `web/src/client/pages/LeftoversSection.tsx` (`looksReady`), `docs/Documentation/Collector.md`; ticket 20261207-03 left this to the maintainer. Decision recorded as D10 in the Requirements file.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: in-progress
Current task: T02

Design: `read_strict` stops refusing month precision (the impossible month is still caught). `propose._the_date` completes a month to `YYYY-MM-01` with evidence saying so; the page's single day still completes a bare year. The window's `looksReady` takes `(YYYY-MM)`. Texts and docs say `(YYYY)`, `(YYYY-MM)` or `(YYYY-MM-DD)`.

### T01: the strict import accepts (YYYY-MM)
Files: `caixa/documents/organized.py`, `caixa/collectors/pdfImport.py`, `web/src/client/pages/LeftoversSection.tsx`, `web/tests/leftovers-section.test.tsx`, `tests/test_organized_names.py`, `tests/test_documents_named_import.py`, `tests/test_library_scan.py`
Verify: `python -m pytest tests/test_organized_names.py tests/test_documents_named_import.py tests/test_library_scan.py tests/test_organized_import.py -q`
- [ ] todo
- [x] done
### T02: a month name completes to its first day
Files: `caixa/library/propose.py`, `tests/test_library_propose.py`, `tests/test_library_names.py`, `docs/Documentation/Collector.md`
Verify: `python -m pytest tests/test_library_propose.py tests/test_library_names.py -q`
- [ ] todo

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
