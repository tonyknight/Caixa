---
id: 20261213-07-python-versus-rust-contract-parity-test-suite
title: "Python versus Rust contract parity test suite"
type: chore
priority: high
status: todo
created: 2026-12-13
updated: 2026-12-13
closed:
notes: "Execution gated until PerfPhaseB and Phase 2 Ask contract stabilize"
parent:
depends_on:
- 20261213-03-async-http-static-server-csp-range-etag-gzip-and
- 20261213-04-lan-mode-mdns-hostname-advertisement-and-host
- 20261213-05-native-read-only-sqlite-and-usearch-hybrid-search
- 20261213-06-embedded-llama-cpp-inference-and-cross-domain-ask
subtasks: []
---

## Description

Build the automated side-by-side contract parity test suite (`tests/test_perf_present_parity.py`) running identical synthetic `PerfPhaseB` multi-domain boxes against Python `caixa serve --read-only` and Rust `caixa-serve` (Requirement R7).

## Acceptance criteria

- [ ] Verifies identical HTTP status codes, headers (`APP_CSP`, `PDF_CSP`, HTML inline script-hash CSP, `ETag`/`304`, `Cache-Control`, `gzip`, multi-slice `206 Range`), and `.caixa/` path traversal refusal across Python and Rust.
- [ ] Verifies matching search rankings/scores, structured filter results, un-indexed fallback behavior, `--max-privacy` filtering (`private` items hidden in `family`/`public` modes), and mutating RPC rejection.
- [ ] Verifies `Ask` `[n]` citation acceptance/refusal parity (via `--llm-url` mock OpenAI server and embedded tiny GGUF fixture) and `0o555`/`0o444` + `--cache-dir` behavior.

## Context

- Requirements: R7, *Risks and assumptions (Contract drift with Python)*.
- Files: `tests/test_perf_present_parity.py`.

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
