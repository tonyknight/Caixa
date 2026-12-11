---
id: 20261210-01-synthetic-performance-benchmark-harness
title: "Synthetic performance benchmark harness"
type: chore
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

Create a repeatable synthetic performance benchmark harness (Requirement R1) that builds a deterministic multi-thousand-item synthetic box (identities, mail conversations with attachments, PDFs with chunks/tags/authors) and measures baseline wall times for initial publish, 3-page incremental `Update the pages`, `link_documents()`, `list_names()`, `maintenance`, and `search`.

## Acceptance criteria

- [ ] Deterministic synthetic large-box builder using synthetic fixtures only (no real personal data).
- [ ] Times initial `publish` (filing + rendering + `sync_chattr`), 3-page incremental redraw, `link_documents()` (`sync_authors` + `sync_tags`), `identities.names.list_names()`, `maintenance.documents()` / `maintenance.groups()`, `documents.search` (lexical + semantic), and `search.text`.
- [ ] Outputs structured JSON + summary table, with a fast smoke test included in default `pytest` (`tests/test_perf_benchmark.py`).
- [ ] Baseline benchmark numbers recorded in ticket Notes for comparison in Ticket 11.

## Context

- Requirements: `docs/ai/Istanbul/PerfPhaseA/(2026-12-10) PerfPhaseA Requirements.md` (R1).
- Synthetic builders in `tests/fixtures/` and `tools/chattr/tests/fixtures/`.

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
