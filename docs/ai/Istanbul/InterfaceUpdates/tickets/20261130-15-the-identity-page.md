---
id: 20261130-15-the-identity-page
title: "The identity page"
type: feature
priority: medium
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on:
- 20261130-03-authors-as-identities
- 20261130-08-chattr-in-a-box-lists-and-entries-as-data
- 20261130-09-the-base-page-and-the-sidebar
- 20261130-14-documents-and-pdf-in-the-shell
subtasks: []
---

## Description

The identity page, drawn by Caixa for every identity: the left filter bar, one calendar, and the
entries of every source merged by time.

## Acceptance criteria

- [ ] Every identity, PDF-only ones included, has a page at `People/<Name>/<Name>.html`.
- [ ] The left bar has the name, kind and category; years and sources as toggles with counts, each with All; links by role; identities and groups in common; Reset filters.
- [ ] Years and sources combine; the calendar shows a week-by-week row per chosen year, or every year; Reset restores all; the address keeps the choice.
- [ ] Entries load by year and are merged by time across sources; with scripts off, the latest year is in the HTML.

## Context

Requirements: R8, D7. `caixa/shell/`; entries from Chattr (ticket 8) and documents (ticket 14).

## Subtasks

See the implementation plan.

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
