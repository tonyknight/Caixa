---
id: 20261212-06-change-log-incremental-sync-and-parallel-batch
title: "change_log incremental sync and parallel batch embedding"
type: feature
priority: high
status: todo
created: 2026-12-12
updated: 2026-12-12
closed:
notes: "Execution gated until Phase 1.5+ collectors land"
parent:
depends_on:
- 20261212-02-derived-index-sqlite-schema-watermarks-and-read
- 20261212-03-usearch-vector-store-adapter-named-spaces-and
- 20261212-04-domain-chunkers-for-pdf-messages-mail-and-social
- 20261212-05-domain-chunkers-for-obsidian-vaults-photos-and
subtasks: []
---

## Description

Implement `caixa/retrieval/sync.py` to synchronize `<box>/.caixa/index.sqlite` and `.caixa/index.<space>.usearch` incrementally from `caixa.sqlite:change_log` (`change > last_change_id`) and run parallel batch embeddings using `caixa.parallel.in_parallel` (Requirements R3, R5).

## Acceptance criteria

- [ ] Handles `change_log` operations incrementally: `insert`, `update` (including live-edited Obsidian notes and `items.privacy` toggles), `link` (updates `chunk_people`/`item_links` with zero re-embedding), and `delete` (tombstones/removes stale chunks and vectors).
- [ ] Editing or appending tail messages only re-chunks affected `session_key` windows rather than historical days (`D5`).
- [ ] Detects `embedding_model` changes cleanly (`model_id != index_state.model_id`) and re-embeds without corrupting or duplicating vectors; recovers cleanly from interrupted runs using `chunk_vectors.state`.
- [ ] Embedding requests batch in parallel via `caixa.parallel.in_parallel`, keeping SQLite/vector persistence serial and crash-safe.

## Context

- Requirements: R3, R5, *Key flows #2*, *Risks and assumptions (SQLite / .usearch crash consistency, Message re-sessionization churn)*.
- Files: `caixa/retrieval/sync.py`, `caixa/documents/embeddings.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_perf_retrieval_sync.py`.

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
