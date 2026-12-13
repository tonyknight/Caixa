---
id: 20261213-02-read-only-box-opener-hybrid-cache-dir-staging-and
title: "Read-only box opener, hybrid cache-dir staging, and max-privacy guard"
type: feature
priority: high
status: todo
created: 2026-12-13
updated: 2026-12-13
closed:
notes: "Execution gated until PerfPhaseB and Phase 2 Ask contract stabilize"
parent:
depends_on:
- 20261213-01-rust-crate-scaffold-armv8-0-a-cross-compile
subtasks: []
---

## Description

Implement the read-only box opener (`tools/caixa-serve/src/box_store.rs`), hybrid portable SD + local eMMC/SSD hot-file staging manager (`tools/caixa-serve/src/cache.rs`, `--cache-dir`), and global `--max-privacy` guard (Requirement R2, Decision D4).

## Acceptance criteria

- [ ] Opens `.caixa/box.yaml`, `.caixa/caixa.sqlite`, and `.caixa/index.sqlite` strictly read-only (`?mode=ro&immutable=1` when idle) and `.caixa/index.<space>.usearch` via `mmap` `view()`, passing `chmod 0o555`/`0o444` tests with zero `-wal`/`-shm` or box writes.
- [ ] When `--cache-dir` is given, computes box/file fingerprints and atomically stages/refreshes hot random-I/O files (`caixa.sqlite`, `index.sqlite`, `index.*.usearch`, optional models) to local SSD/eMMC with priority ordering and free-space safety checks (`>= 10%` or `512 MB` reserve).
- [ ] Falls back transparently to reading un-staged files directly from the self-contained SD card box when `--cache-dir` is omitted or lacks free space.
- [ ] Enforces `--max-privacy` (`public` | `family` | `private`) globally across box metadata, search results, and RPC outputs.

## Context

- Requirements: R2, D4, *Key flows #1*, *Risks and assumptions (eMMC space exhaustion)*.
- Files: `tools/caixa-serve/src/{box_store,cache}.rs`.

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
