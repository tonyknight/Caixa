---
id: 20261213-03-async-http-static-server-csp-range-etag-gzip-and
title: "Async HTTP static server, CSP, Range, ETag, gzip, and embedded React UI"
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
- 20261213-02-read-only-box-opener-hybrid-cache-dir-staging-and
subtasks: []
---

## Description

Implement the async `tokio` + `axum` + `tower-http` static/media HTTP server and embedded React UI bundle (`tools/caixa-serve/src/http.rs`, embedding `caixa/data/web/` with `--web-dir` override) matching `caixa/web.py`'s security, caching, and streaming contract (Requirement R3, Decision D3).

## Acceptance criteria

- [ ] Serves `/` and `/app/*` from embedded `caixa/data/web/` (or `--web-dir`) with `APP_CSP` and returns `read_only: true` on `/api/caixa/status` plus heartbeat SSE on `/api/caixa/events`.
- [ ] Serves `/box/<path>` with strict canonical box confinement (refusing `.caixa/` and traversal escapes), MIME allowlist (`INLINE`), `PDF_CSP` (`frame-ancestors 'self'`), `nosniff`, and inline HTML script-hash CSP matching `PAGE_SCRIPTS`.
- [ ] Implements weak `ETag` / `If-None-Match` (`304`), `Cache-Control: no-cache` (keeping `no-store` on `/api/caixa/*`), streaming `gzip`, and async `206 Partial Content` `Range` video/audio seeking while keeping active non-LLM RSS `<= 80 MB`.

## Context

- Requirements: R1, R3, D3, *Key flows #3*.
- Reference behavior: `caixa/web.py`, `tests/test_web_server.py`.
- Files: `tools/caixa-serve/src/http.rs`, `tools/caixa-serve/build.rs` (if validating `caixa/data/web/`).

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
