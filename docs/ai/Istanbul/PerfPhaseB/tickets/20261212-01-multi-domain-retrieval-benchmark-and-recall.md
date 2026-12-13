---
id: 20261212-01-multi-domain-retrieval-benchmark-and-recall
title: "Multi-domain retrieval benchmark and recall harness"
type: chore
priority: high
status: todo
created: 2026-12-12
updated: 2026-12-12
closed:
notes: "Execution gated until Obsidian, Photos, and Video collectors land on working"
parent:
depends_on: []
subtasks: []
---

## Description

Build a deterministic multi-domain synthetic retrieval benchmark and recall validation harness (`tests/perf_retrieval_benchmark.py` and fast CI smoke test `tests/test_perf_retrieval.py`) before implementing Phase B components (Requirement R1).

Execution gate: Hold execution until Obsidian/Markdown, Photos, and Video collectors are merged into `working` and real baseline counts can be captured.

## Acceptance criteria

- [ ] Generates deterministic synthetic chunks across all 7 domains (`pdf`, `message`, `mail`, `social`, `note`, `photo`, `video`) at configurable scale (default large run `250k–500k` chunks, plus fast smoke scale inside default `pytest`).
- [ ] Measures initial index build time, incremental `change_log` delta sync time, cold/warm p50/p95 query latency (unfiltered and tight-filtered), peak RSS memory, and on-disk index size.
- [ ] Compares ANN/hybrid recall@20 against exact brute-force float32 cosine similarity (target recall@20 >= 0.98).
- [ ] Records baseline exact-NumPy latency/RSS vs. post-PerfPhaseB figures for Ticket 9 comparison.

## Context

- Requirements: R1, D1, D2.
- Execution starts only after Obsidian, Photos, and Video collectors are implemented and `2026-Istanbul/PerfPhaseB` is branched from `working`.
- Files: `tests/perf_retrieval_benchmark.py`, `tests/test_perf_retrieval.py`.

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
