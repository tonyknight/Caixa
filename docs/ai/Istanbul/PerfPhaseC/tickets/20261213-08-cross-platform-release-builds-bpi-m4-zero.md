---
id: 20261213-08-cross-platform-release-builds-bpi-m4-zero
title: "Cross-platform release builds, BPI-M4 Zero validation, and completion"
type: chore
priority: medium
status: todo
created: 2026-12-13
updated: 2026-12-13
closed:
notes: "Execution gated until PerfPhaseB and Phase 2 Ask contract stabilize"
parent:
depends_on:
- 20261213-01-rust-crate-scaffold-armv8-0-a-cross-compile
- 20261213-02-read-only-box-opener-hybrid-cache-dir-staging-and
- 20261213-03-async-http-static-server-csp-range-etag-gzip-and
- 20261213-04-lan-mode-mdns-hostname-advertisement-and-host
- 20261213-05-native-read-only-sqlite-and-usearch-hybrid-search
- 20261213-06-embedded-llama-cpp-inference-and-cross-domain-ask
- 20261213-07-python-versus-rust-contract-parity-test-suite
subtasks: []
---

## Description

Deliver cross-platform release packaging (`aarch64` ARMv8.0-A Linux, `x86_64` Linux, macOS, Windows), minimal `Dockerfile`, Banana Pi BPI-M4 Zero appliance & `systemd` setup documentation (`docs/Documentation/ApplianceBpiM4Zero.md`), real BPI-M4 Zero (4 GB) hardware validation, `Development.md` update, full test/parity verification, and the finalized Completion report (Requirements R1, R7).

## Acceptance criteria

- [ ] Cross-platform builds compile cleanly with `GGML_NATIVE=OFF` (`ARMv8.0-A` baseline verified) and minimal `Dockerfile` builds and serves a synthetic box read-only.
- [ ] `docs/Documentation/ApplianceBpiM4Zero.md` documents eMMC + portable read-only SD layout, `--cache-dir`, mDNS `--hostname`, and `systemd` unit configuration.
- [ ] End-to-end validation passes on real **Banana Pi BPI-M4 Zero (4 GB)** hardware (benchmarked boot time, RSS headroom, streaming, LAN `.local` access, and 1.5B–3B local `Ask`).
- [ ] Full Rust, parity, Caixa, Chattr, `mypy`, web, and `bora dev lint "Istanbul/PerfPhaseC"` checks pass; `Development.md` updated and Completion report built via `bora dev report build "Istanbul/PerfPhaseC"`.

## Context

- Requirements: R1, R7, *Testing requirements*.
- Files: `tools/caixa-serve/Dockerfile`, `docs/Documentation/ApplianceBpiM4Zero.md`, `Development.md`, `docs/ai/Istanbul/PerfPhaseC/(YYYY-MM-DD) PerfPhaseC Completion.md`.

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
