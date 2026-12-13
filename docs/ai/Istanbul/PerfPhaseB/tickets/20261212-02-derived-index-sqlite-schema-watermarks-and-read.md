---
id: 20261212-02-derived-index-sqlite-schema-watermarks-and-read
title: "Derived index.sqlite schema, watermarks, and read-only support"
type: feature
priority: high
status: todo
created: 2026-12-12
updated: 2026-12-12
closed:
notes: "Execution gated until Phase 1.5+ collectors land"
parent:
depends_on: []
subtasks: []
---

## Description

Implement `caixa/retrieval/store.py` managing the derived `<box>/.caixa/index.sqlite` database (Requirement R2): chunks metadata, `chunks_fts` FTS5 virtual table, normalized `chunk_items`/`chunk_people`/`chunk_tags` filter tables, `item_links` graph edges, `chunk_vectors` sync state, and `index_state` watermarks.

## Acceptance criteria

- [ ] `.caixa/index.sqlite` initializes cleanly under `<box>/.caixa/` with `WAL` mode + 30 s timeout when writable and zero mutations to archival `caixa.sqlite`.
- [ ] Supports clean `?mode=ro&immutable=1` opens on idle databases inside `chmod 0555` / `0444` directories without creating `-wal` or `-shm` sidecar files.
- [ ] Supports deleting and rebuilding `.caixa/index.sqlite` cleanly from scratch without affecting archival records in `caixa.sqlite`.
- [ ] Schema supports multiple named vector spaces (`text`, `visual`) in `index_state` and `chunk_vectors`, privacy constraints (`private`, `family`, `public`), geo fields (`latitude`, `longitude`, `place_text`), and `item_links`.

## Context

- Requirements: R2, R5, *Data model*, D1, D4.
- Files: `caixa/retrieval/__init__.py`, `caixa/retrieval/store.py`, `tests/test_perf_retrieval_store.py`.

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
