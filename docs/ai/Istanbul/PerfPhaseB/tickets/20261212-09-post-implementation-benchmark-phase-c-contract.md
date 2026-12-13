---
id: 20261212-09-post-implementation-benchmark-phase-c-contract
title: "Post-implementation benchmark, Phase C contract doc, and completion"
type: chore
priority: medium
status: todo
created: 2026-12-12
updated: 2026-12-12
closed:
notes: "Execution gated until Phase 1.5+ collectors land"
parent:
depends_on:
- 20261212-01-multi-domain-retrieval-benchmark-and-recall
- 20261212-02-derived-index-sqlite-schema-watermarks-and-read
- 20261212-03-usearch-vector-store-adapter-named-spaces-and
- 20261212-04-domain-chunkers-for-pdf-messages-mail-and-social
- 20261212-05-domain-chunkers-for-obsidian-vaults-photos-and
- 20261212-06-change-log-incremental-sync-and-parallel-batch
- 20261212-07-unified-cross-domain-hybrid-retriever-and
- 20261212-08-cross-domain-ask-ui-wiring-and-phase-2-raft-and
subtasks: []
---

## Description

Re-run the Ticket 1 synthetic 250k–500k retrieval benchmark & recall comparison, document the frozen `.caixa/index.*` read-only binary/SQLite contract for Phase C's Rust server (`docs/Documentation/IndexContract.md`), update `Development.md`, run the full verification suite across Caixa, Chattr, `mypy`, and web, and finalize the `PerfPhaseB` Completion report (Requirements R1, R7, R8).

## Acceptance criteria

- [ ] Post-PerfPhaseB 250k–500k benchmark meets p95 <= 20 ms latency, bounded RSS, incremental delta scaling, and recall@20 >= 0.98 vs. Ticket 1 exact-NumPy baseline.
- [ ] Phase C read-only `.caixa/index.sqlite` + `usearch` contract documented and verified against `chmod 0555` / `0444` directories.
- [ ] Full Caixa `pytest`, standalone `tools/chattr` `pytest` (zero `caixa` imports), `mypy`, web build/tests, and `bora dev lint "Istanbul/PerfPhaseB"` pass.
- [ ] `Development.md` updated and Completion report generated via `bora dev report build "Istanbul/PerfPhaseB"` with real-box manual testing guide.

## Context

- Requirements: R1, R7, R8, *Testing requirements*.
- Files: `docs/Documentation/IndexContract.md`, `Development.md`, `docs/ai/Istanbul/PerfPhaseB/(YYYY-MM-DD) PerfPhaseB Completion.md`.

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
