---
id: 20261213-06-embedded-llama-cpp-inference-and-cross-domain-ask
title: "Embedded llama.cpp inference and cross-domain Ask citation verifier"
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
- 20261213-05-native-read-only-sqlite-and-usearch-hybrid-search
subtasks: []
---

## Description

Compile `llama.cpp` directly into `caixa-serve` (`llama-cpp-2` FFI built cleanly for `ARMv8.0-A` NEON, `GGML_NATIVE=OFF`) to run query embeddings and local `1.5B–3B Q4_K_M` generation inside the binary (`tools/caixa-serve/src/ask.rs`), paired with deterministic `[n]` citation verification across all 7 domains (`tools/caixa-serve/src/verify.rs`), optional `--llm-url` remote override, and graceful search-only mode without a model (Requirement R6, Decision D2).

## Acceptance criteria

- [ ] Loads GGUF chat and optional embedding models via `llama-cpp-2` with bounded `--llm-threads`, `--llm-ctx`, and RAM headroom checks protecting HTTP/media serving on 4 GB / 2 GB BPI-M4 Zero boards.
- [ ] Executes retrieval + `4–6` concise passage prompt formatting matching Phase 2's frozen `Ask` schema and deterministically refuses any answer whose `[n]` citations fail verification across PDFs, Messages, Mail, Social, Photos, Videos (`start_ms..end_ms`), or Obsidian headings.
- [ ] Supports optional `--llm-url` OpenAI-compatible remote endpoint override and degrades cleanly to full-speed search/browse mode when no GGUF model or URL is configured (or model load fails on constrained 2 GB RAM).

## Context

- Requirements: R1, R6, D2, *Key flows #5*, *Risks and assumptions (Single-process OOM bounds)*.
- Reference: `caixa/documents/ask.py` and Phase 2's stabilized `Ask` prompt/response schema.
- Files: `tools/caixa-serve/src/{ask,verify}.rs`.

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
