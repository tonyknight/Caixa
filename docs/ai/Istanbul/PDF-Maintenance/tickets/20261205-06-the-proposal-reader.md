---
id: 20261205-06-the-proposal-reader
title: "The proposal reader"
type: feature
priority: medium
status: todo
created: 2026-12-05
updated: 2026-12-05
closed:
notes: ""
parent:
depends_on: []
subtasks: []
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

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
