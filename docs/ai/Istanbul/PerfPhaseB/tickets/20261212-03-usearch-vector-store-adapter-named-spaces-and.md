---
id: 20261212-03-usearch-vector-store-adapter-named-spaces-and
title: "usearch vector store adapter, named spaces, and legacy chunks seed"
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
subtasks: []
---

## Description

Implement the `usearch` vector store adapter (`caixa/retrieval/vectors.py`) supporting memory-mapped `f16` HNSW indexes per named `(space, model_id)` (`D1`, `D2`, `D4`), atomic file updates, one-time lossless seeding from `caixa.sqlite:chunks` (`D3`), and an explicit `caixa index prune-legacy` (`VACUUM`) command.

## Acceptance criteria

- [ ] `caixa/retrieval/vectors.py` manages `<box>/.caixa/index.<space>.usearch` with `f16` quantization by default (`dtype` tracked in `index_state`), `view=True` read-only `mmap` opens inside `chmod 0555` / `0444` directories, and atomic temp-file swap on save.
- [ ] Supports exact filtered scoring via `get(ids)` for tight subsets and HNSW top-k `search()` for general/wide queries.
- [ ] First index build seeds matching-model embeddings from `caixa.sqlite:chunks` without re-embedding; new vectors write only to `.caixa/index.*`.
- [ ] Explicit `caixa index prune-legacy` (CLI + Service) removes legacy `chunks.embedding` BLOBs cleanly and runs `VACUUM`; `tests/test_dependencies.py` passes with `usearch` declared in `pyproject.toml` and `caixa/requirements.py`.

## Context

- Requirements: R3, R8, D1, D2, D3, D4, *Key flows #1*.
- Files: `caixa/retrieval/vectors.py`, `caixa/requirements.py`, `pyproject.toml`, `caixa/service.py`, `caixa/cli.py`, `tests/test_perf_retrieval_vectors.py`.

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
