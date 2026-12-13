---
id: 20261212-07-unified-cross-domain-hybrid-retriever-and
title: "Unified cross-domain hybrid retriever and adaptive filtered search"
type: feature
priority: high
status: todo
created: 2026-12-12
updated: 2026-12-12
closed:
notes: "Execution gated until Phase 1.5+ collectors land"
parent:
depends_on:
- 20261212-03-usearch-vector-store-adapter-named-spaces-and
- 20261212-06-change-log-incremental-sync-and-parallel-batch
subtasks: []
---

## Description

Implement unified cross-domain hybrid retrieval (`caixa/retrieval/search.py`) combining FTS5 BM25 + named-space ANN via RRF (`FUSION = 60`), adaptive filtered search (`D2`), hard `privacy` enforcement, structured filters, and delegation + `--read-only` fallback in `caixa/documents/search.py` and `caixa/textsearch.py` (`D3`, `D4`, Requirement R6).

## Acceptance criteria

- [ ] Hybrid retrieval fuses FTS5 (`chunks_fts`) and active `usearch` vector spaces (`text`, plus `visual` when present) via reciprocal rank fusion across all 7 domains.
- [ ] Adaptive filtered search scores all SQLite-filtered candidates directly via `usearch.get(ids)` when `<= 2,000` match (100% recall on narrow slices) and uses adaptive over-fetch when `> 2,000` match.
- [ ] Hard `privacy` filter enforces allowed levels (`private`/`family`/`public`) in SQLite and post-check; toggling an item to `private` hides it immediately after `sync`.
- [ ] Existing `caixa/documents/search.py` and `caixa/textsearch.py` APIs delegate to `caixa.retrieval.search` when `.caixa/index.sqlite` is present and fall back transparently to `caixa.sqlite` on un-indexed / `--read-only` boxes.

## Context

- Requirements: R6, D1, D2, D3, D4, *Key flows #3 & #4*.
- Files: `caixa/retrieval/search.py`, `caixa/documents/search.py`, `caixa/textsearch.py`, `tests/test_perf_retrieval_search.py`.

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
