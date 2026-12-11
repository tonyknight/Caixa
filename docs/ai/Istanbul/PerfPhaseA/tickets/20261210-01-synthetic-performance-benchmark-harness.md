---
id: 20261210-01-synthetic-performance-benchmark-harness
title: Synthetic performance benchmark harness
type: chore
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: 'Baseline benchmark captured (3,100 pages: 5.45s incremental, 1.06s list_names, 0.86s link_documents)'
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Create a repeatable synthetic performance benchmark harness (Requirement R1) that builds a deterministic multi-thousand-item synthetic box (identities, mail conversations with attachments, PDFs with chunks/tags/authors) and measures baseline wall times for initial publish, 3-page incremental `Update the pages`, `link_documents()`, `list_names()`, `maintenance`, and `search`.

## Acceptance criteria

- [x] Deterministic synthetic large-box builder using synthetic fixtures only (no real personal data).
- [x] Times initial `publish` (filing + rendering + `sync_chattr`), 3-page incremental redraw, `link_documents()` (`sync_authors` + `sync_tags`), `identities.names.list_names()`, `maintenance.documents()` / `maintenance.groups()`, `documents.search` (lexical + semantic), and `search.text`.
- [x] Outputs structured JSON + summary table, with a fast smoke test included in default `pytest` (`tests/test_perf_benchmark.py`).
- [x] Baseline benchmark numbers recorded in ticket Notes for comparison in Ticket 11.

## Context

- Requirements: `docs/ai/Istanbul/PerfPhaseA/(2026-12-10) PerfPhaseA Requirements.md` (R1).
- Synthetic builders in `tests/fixtures/` and `tools/chattr/tests/fixtures/`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

### T01: Synthetic benchmark module and smoke test
Files: `tests/perf_benchmark.py` (new), `tests/test_perf_benchmark.py` (new).
Notes: Builds a deterministic synthetic box (identities, WhatsApp/Mail conversations, synthetic PNG attachments, PDFs with pages/tags/authors/chunks, pending `found_names`) and measures wall times for `publish_initial`, `publish_incremental_3`, `link_documents`, `list_names`, `maintenance`, `search_documents`, and `search_text`. Smoke test runs in default `pytest`.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_benchmark.py`
- [x] done

### T02: Run baseline synthetic benchmark and record baseline numbers
Files: `docs/ai/Istanbul/PerfPhaseA/tickets/20261210-01-synthetic-performance-benchmark-harness.md`.
Notes: Run `tests/perf_benchmark.py` at default synthetic scale (`--people 600 --threads 2500 --pdfs 600 --attachments 1000 --found-names 250 --workers 4`) and record baseline numbers in Notes/Completion report for Ticket 11 comparison.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_benchmark.py && PYTHONUNBUFFERED=1 .venv/bin/python tests/perf_benchmark.py --people 600 --threads 2500 --pdfs 600 --attachments 1000 --found-names 250 --workers 4`
- [x] done

## Completion report

- **Outcome:** Created `tests/perf_benchmark.py` and `tests/test_perf_benchmark.py`, measuring `build_fixture`, `link_documents`, `publish_initial`, `publish_incremental_3`, `publish_index_only`, `list_names`, `maintenance`, `search_documents`, and `search_text` on synthetic family data. Recorded baseline run at 600 people / 2,500 mail threads / 3,100 pages / 600 PDFs / 1,000 attachments / 253 pending names / 4 workers (`link_documents`: 0.8573 s, `publish_initial`: 5.7184 s, `publish_incremental_3`: 5.4512 s, `publish_index_only`: 1.3593 s, `list_names`: 1.0623 s, `maintenance`: 0.0207 s, `search_documents`: 0.0053 s, `search_text`: 0.0147 s).
- **Files:** `tests/perf_benchmark.py`, `tests/test_perf_benchmark.py`, `docs/ai/Istanbul/PerfPhaseA/tickets/20261210-01-synthetic-performance-benchmark-harness.md`.
- **Errors:** Fixed `Master.add_alias` argument order, `document_fields` schema columns (`state='applied'`), and `maintenance.candidates` function name during initial harness bring-up.
- **Verify:** `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_benchmark.py` -> 1 passed (0.86 s); `--people 600 --threads 2500 --pdfs 600 --attachments 1000 --found-names 250 --workers 4` -> baseline table captured; `mypy` unchanged at 41 baseline errors.

## Review

2026-12-10, in session. **Verdict: clean.** Smoke test ran RED (`ModuleNotFoundError`) then GREEN; uses synthetic data (`bigbox.name_of`, `fixtures.family`, `Maria Costa`) only; exercises real `WhatsApp.refresh`, `link_documents`, `list_names`, `maintenance`, `documents.search`, and `textsearch`. Baseline numbers clearly expose the incremental redraw (5.45s vs 5.72s full), `list_names` (1.06s), and `link_documents` (0.86s) bottlenecks.

## Notes

- **2026-12-10 Baseline run (`--people 600 --threads 2500 --pdfs 600 --attachments 1000 --found-names 250 --workers 4`):**
  - Counts: `people=600, mail_threads=2500, pages=3100, items=9903, documents=600, chunks=1200, pending_names=253, maint_text_candidates=120, maint_groups=120, hits_documents=20, hits_text=50`
  - `build_fixture`: `0.5978 s`
  - `link_documents`: `0.8573 s`
  - `publish_initial`: `5.7184 s`
  - `publish_incremental_3`: `5.4512 s`
  - `publish_index_only`: `1.3593 s`
  - `list_names`: `1.0623 s`
  - `maintenance`: `0.0207 s`
  - `search_documents`: `0.0053 s`
  - `search_text`: `0.0147 s`
