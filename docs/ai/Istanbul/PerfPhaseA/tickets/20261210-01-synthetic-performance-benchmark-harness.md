---
id: 20261210-01-synthetic-performance-benchmark-harness
title: Synthetic performance benchmark harness
type: chore
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: in-progress
current_task: T02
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

Status: in-progress
Current task: T02

### T01: Synthetic benchmark module and smoke test
Files: `tests/perf_benchmark.py` (new), `tests/test_perf_benchmark.py` (new).
Notes: Builds a deterministic synthetic box (identities, WhatsApp/Mail conversations, synthetic PNG attachments, PDFs with pages/tags/authors/chunks, pending `found_names`) and measures wall times for `publish_initial`, `publish_incremental_3`, `link_documents`, `list_names`, `maintenance`, `search_documents`, and `search_text`. Smoke test runs in default `pytest`.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_benchmark.py`
- [x] done

### T02: Run baseline synthetic benchmark and record baseline numbers
Files: `docs/ai/Istanbul/PerfPhaseA/tickets/20261210-01-synthetic-performance-benchmark-harness.md`.
Notes: Run `tests/perf_benchmark.py` at default synthetic scale (`--people 200 --threads 600 --pdfs 200 --workers 4`) and record baseline numbers in Notes/Completion report for Ticket 11 comparison.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_benchmark.py && PYTHONUNBUFFERED=1 .venv/bin/python tests/perf_benchmark.py --people 200 --threads 600 --pdfs 200 --workers 4`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
