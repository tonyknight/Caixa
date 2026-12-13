---
id: 20261210-09-web-server-single-read-caching-and-compression
title: Web server single-read, caching, and compression
type: feature
priority: medium
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Done (25 web server tests green, mypy 0 new errors)
parent:
depends_on: []
subtasks:
- id: T01
  title: Single-read _box_file() via resolve_box_file() and mtime-cached page_scripts()
  status: done
- id: T02
  title: ETag/304 Not Modified, Cache-Control no-cache, and gzip compression
  status: done
---
## Description

Optimize `caixa/web.py` serving paths (Requirement R9): eliminate double file reads in `_box_file()`, cache `page_scripts()` in `_box_page()`, and add `ETag`/`304 Not Modified`, `Cache-Control: no-cache`, and `gzip` compression for static/box assets.

## Acceptance criteria

- [x] `_box_file()` resolves file path/MIME without calling `browse.file`'s eager 2 MB UTF-8 content read.
- [x] `_box_page()` caches loaded `page_scripts()` in memory, refreshing automatically when script mtimes change.
- [x] `/box/*` and `/app/*` static responses emit `ETag`, return `304 Not Modified` on matching `If-None-Match`, use `Cache-Control: no-cache` (keeping `no-store` on `/api/caixa/*`), and gzip-compress eligible non-Range responses when `Accept-Encoding: gzip` is sent.

## Context

- Requirements: R9.
- Files: `caixa/web.py`, `caixa/service.py`.

## Subtasks

- [x] T01: Single-read `_box_file()` via `resolve_box_file()` and mtime-cached `page_scripts()`
- [x] T02: `ETag`/`304 Not Modified`, `Cache-Control: no-cache`, and `gzip` compression

## Implementation plan

Status: done
Current task: T02

### T01: Single-read `_box_file()` via `resolve_box_file()` and mtime-cached `page_scripts()`
1. `caixa/service.py`: Extract `resolve_box_file(path)` returning metadata (`path`, `name`, `mime`, `size`, `modified`, `mtime_ns`, `absolute`) without reading file contents; have `browse_file()` call it and only read `content` for RPC callers.
2. `caixa/web.py`: Update `_box_file()` to call `self.server.service.resolve_box_file(path)` (preserving error status mapping). Cache `page_scripts()` (and its CSP hashes & script version token) in memory keyed by `(mtime_ns, size)` of each template file so unchanged scripts never hit disk again while modified scripts refresh automatically.

### T02: `ETag`/`304 Not Modified`, `Cache-Control: no-cache`, and `gzip` compression
1. `caixa/web.py`: Update `_headers()` so `extra` can set `Cache-Control: no-cache` without emitting duplicate `Cache-Control` headers (`no-store` remains default for `/api/caixa/*` and errors).
2. Add weak `ETag` + `If-None-Match` `304 Not Modified` handling for `/`, `/index.html`, `MAIL_WINDOWS`, `/app/*`, `/box/*` (including `_box_page` carrying script-token suffix so updated JS invalidates cached HTML), and `/library/*`.
3. Add `Vary: Accept-Encoding` and `gzip` compression (`compresslevel=5`) for eligible non-Range `200` responses (`>= 512` bytes, compressible MIME types) when `Accept-Encoding` includes `gzip`.

## Completion report

- **Outcome:** All 3 Acceptance Criteria and T01–T02 subtasks completed and verified (review clean).
- **Files:** `caixa/service.py`, `caixa/web.py`, `tests/test_web_server.py`.
- **Errors:** None (0 mypy errors on `caixa/web.py`; `caixa` total `<= 41` baseline errors).
- **Verify:** `CAIXA_APPLE_INTELLIGENCE=/nonexistent PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_web_server.py` (all 25 tests passing) + `mypy --python-version 3.12 caixa/web.py caixa`.

## Notes

- 2026-12-10: Ticket 9 complete — single-read `resolve_box_file()`, mtime-keyed `page_scripts()` cache, `ETag`/`304`, `Cache-Control: no-cache` (preserving `no-store` on `/api/caixa/*`), and `gzip` compression verified across 25 `test_web_server.py` cases.
