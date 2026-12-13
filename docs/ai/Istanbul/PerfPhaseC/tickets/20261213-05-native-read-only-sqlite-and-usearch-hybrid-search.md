---
id: 20261213-05-native-read-only-sqlite-and-usearch-hybrid-search
title: "Native read-only SQLite and usearch hybrid search and RPC layer"
type: feature
priority: high
status: todo
created: 2026-12-13
updated: 2026-12-13
closed:
notes: "Execution gated until PerfPhaseB and Phase 2 Ask contract stabilize"
parent:
depends_on:
- 20261213-02-read-only-box-opener-hybrid-cache-dir-staging-and
- 20261213-03-async-http-static-server-csp-range-etag-gzip-and
subtasks: []
---

## Description

Implement native read-only hybrid retrieval (`tools/caixa-serve/src/retrieval.rs`) via `rusqlite` + `usearch` Rust crate against `PerfPhaseB`'s frozen `docs/Documentation/IndexContract.md`, plus the read-only `/api/caixa/rpc` method router (`tools/caixa-serve/src/rpc.rs`) (Requirement R5, Decisions D3, D4).

## Acceptance criteria

- [ ] Reads `.caixa/index.sqlite` + `.caixa/index.<space>.usearch` (via `mmap` `view()`) cleanly from local `--cache-dir` or direct SD card reads with zero Python/NumPy dependency.
- [ ] Replicates Phase B retrieval semantics: FTS5 BM25 (`chunks_fts`), exact `usearch.get(ids)` scoring when SQLite predicates narrow candidates `<= 2,000`, adaptive HNSW over-fetch above threshold, RRF (`FUSION = 60`), structured filters (`domain`, `person_id`, date, `tag`, geo/place), 1-hop `item_links` expansion, and `--max-privacy` enforcement.
- [ ] Falls back seamlessly to read-only `caixa.sqlite` queries when a box has not yet built `.caixa/index.sqlite`.
- [ ] Serves read-only `/api/caixa/rpc` methods matching `web/src/` JSON envelopes and refuses any mutating method cleanly (`read_only` error code).

## Context

- Requirements: R2, R5, D3, D4, *Key flows #4*, `docs/Documentation/IndexContract.md` (created in `PerfPhaseB`).
- Files: `tools/caixa-serve/src/{retrieval,rpc}.rs`.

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
