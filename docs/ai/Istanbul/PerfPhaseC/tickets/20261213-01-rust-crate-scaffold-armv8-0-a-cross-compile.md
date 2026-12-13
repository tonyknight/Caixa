---
id: 20261213-01-rust-crate-scaffold-armv8-0-a-cross-compile
title: "Rust crate scaffold, ARMv8.0-A cross-compile config, and BPI-M4 Zero benchmark"
type: chore
priority: high
status: todo
created: 2026-12-13
updated: 2026-12-13
closed:
notes: "Execution gated until PerfPhaseB (IndexContract.md) and Phase 2 Ask contract stabilize on working"
parent:
depends_on: []
subtasks: []
---

## Description

Scaffold the standalone Rust workspace at `tools/caixa-serve/` building `caixa-serve` (Decisions D2, D5; Requirement R1), configure baseline `aarch64` (`ARMv8.0-A` NEON, `GGML_NATIVE=OFF`) C++/Rust cross-compilation for the Banana Pi BPI-M4 Zero (Allwinner H618, 2 GB / 4 GB LPDDR4), and establish a boot-time & RSS budget benchmark harness.

Execution gate: Hold execution until `Istanbul/PerfPhaseB` (`docs/Documentation/IndexContract.md`) and Phase 2's `Ask` schema land on `working`.

## Acceptance criteria

- [ ] `tools/caixa-serve/` builds `caixa-serve` cleanly via `cargo test` and `cargo clippy --all-targets -- -D warnings`.
- [ ] `aarch64-unknown-linux-gnu` check/build targets baseline `ARMv8.0-A` cleanly (`GGML_NATIVE=OFF`, no ARMv8.2+ `fp16` FMA or `sdot` instructions).
- [ ] Startup & RSS benchmark harness measures cold boot (`< 50 ms`), idle HTTP RSS (`<= 25 MB`), and memory headroom on 4 GB / 2 GB targets.

## Context

- Requirements: R1, D2, D5, *Risks and assumptions (C++/CMake cross-compilation)*.
- Execution starts only after `PerfPhaseB` and Phase 2 `Ask` contracts stabilize, on branch `2026-Istanbul/PerfPhaseC` branched from `working`.
- Files: `tools/caixa-serve/Cargo.toml`, `tools/caixa-serve/.cargo/config.toml`, `tools/caixa-serve/src/{main,cli,config}.rs`.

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
