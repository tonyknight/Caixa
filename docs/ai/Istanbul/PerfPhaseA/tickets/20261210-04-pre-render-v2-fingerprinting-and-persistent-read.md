---
id: 20261210-04-pre-render-v2-fingerprinting-and-persistent-read
title: Pre-render v2 fingerprinting and persistent read-only worker pool
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Pre-render v2 fingerprinting and persistent read-only worker pool complete
parent:
depends_on:
- 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all
subtasks: []
plan_status: done
current_task:
---
## Description

Replace post-render context hashing with pre-render `"v2:"` input fingerprinting (clean break per Decision D2), filter dirty pages in the parent process before worker dispatch, and load `Renderer` + `_Relations` once per read-only worker process via a `ProcessPoolExecutor` initializer (Requirement R4).

## Acceptance criteria

- [x] `_page_fingerprint()` hashes all inputs affecting rendered HTML (`_templates`, `PageSpec` metadata, message hashes/versions, conversations, handles, attachments + playable state, reactions, summaries, `page_links`, `identity`, `identity_documents`, `relations`) with a `"v2:"` prefix before building contexts or data islands.
- [x] Unchanged pages skip `_message_page` / `_mail_page` / Jinja / island serialization completely.
- [x] Clean break (D2): legacy `v1` entries in `pages.fingerprints.json` without `"v2:"` trigger a one-time redraw and record `"v2:"`; subsequent runs skip unchanged pages.
- [x] `_draw_in_workers()` filters dirty pages in parent first, skips pool spawn when 0 or few pages are dirty, and uses `initializer=_init_worker` opening `DatabaseManager(..., read_only=True)` once per worker process.
- [x] Explicit tests verify invalidation for every input type and byte-identical HTML output between full and incremental renders.

## Context

- Requirements: R4, D1, D2.
- Note from `Social`: `page_links` items carry `group`, `source`, `links`, and `index.html` dashboard uses `extra_sources`; `_message_page` currently calls `relations.related(spec, up)` twice (`pages.py:551,563`).
- Files: `tools/chattr/src/chattr/pages.py`, `tools/chattr/src/chattr/render.py`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task:

### T01: Pre-render v2 input fingerprinting and single related lookup
Files: `tools/chattr/src/chattr/pages.py`, `tools/chattr/tests/test_render_unchanged.py`.
Notes: Add `_page_fingerprint(site, relations, spec) -> str` returning `"v2:" + sha256` over template fingerprint, `PageSpec` metadata, conversations/participants, full message rows (excluding derived `local`), reactions, attachments + playable copy + inline mail CID files, reply targets, referenced handles/owner flags, `spec.mail` entries + summaries, `relations.related`/`mail`, `page_links` (`group`/`source`/`links`), `identity`, and `identity_documents`. Pre-filter unchanged pages before `_message_page`/`_mail_page`; remove post-render `json.dumps(context)` hashing in `_Site.draw()`; compute `relations.related(spec, up)` once per `_message_page`.
Verify: `(cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_render_unchanged.py tests/test_render_pages.py tests/test_render_workers.py tests/test_rebuild.py)`
- [x] done

### T02: Parent dirty filtering and persistent read-only ProcessPoolExecutor workers
Files: `tools/chattr/src/chattr/pages.py`, `tools/chattr/tests/test_render_workers.py`, `tools/chattr/tests/test_render_unchanged.py`.
Notes: Partition unchanged vs dirty pages in parent `render_pages()` via `_page_fingerprint()` before worker dispatch; skip pool creation when `not dirty` or `len(dirty) < parallel_from`. Use `ProcessPoolExecutor(initializer=_init_worker, initargs=...)` opening `DatabaseManager(database, read_only=True)` once per worker process and holding `_Site` + `_Relations` in module global `_WORKER`; keep `_draw_share` worker entry point name and fall back cleanly in-process on failure.
Verify: `(cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_render_unchanged.py tests/test_render_workers.py tests/test_render_pages.py tests/test_rebuild.py) && .venv/bin/python -m mypy --python-version 3.12 tools/chattr/src/chattr/pages.py`
- [x] done

## Completion report

- **Outcome:** Replaced post-render context hashing in `tools/chattr/src/chattr/pages.py` with pre-render `"v2:"` input fingerprinting (clean break per D2), deduplicated `relations.related(spec, up)` in `_message_page()`, filtered dirty pages in the parent before worker dispatch (skipping pool spawn below threshold / at zero dirty), and introduced `_init_worker` opening `DatabaseManager(..., read_only=True)` once per worker process for `_draw_share`.
- **Files:** `tools/chattr/src/chattr/pages.py`, `tools/chattr/tests/test_render_unchanged.py`, `tools/chattr/tests/test_render_workers.py`.
- **Errors:** Fixed one `index` variable type reuse error flagged by `mypy`; `tools/chattr/src/chattr/pages.py` now reports `5` pre-existing errors (down from `7`), `0` new errors, and `caixa` `mypy` holds at `41 errors in 16 files`.
- **Verify:** `(cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_render_unchanged.py tests/test_render_workers.py tests/test_render_pages.py tests/test_rebuild.py)` -> `78 passed in 5.22s`.
- **Review:** Clean (zero `caixa` imports in `tools/chattr/src/`, full byte-for-byte parity verified between incremental, fresh, and parallel worker renders).

## Notes

Append-only running log. Each entry dated.

### 2026-12-10
Completed T01: pre-render v2 input fingerprinting, clean break for v1 entries, single related lookup (76 passed).

### 2026-12-10
Completed T02 & review clean: parent dirty filtering + persistent read-only worker pool (78 passed, 0 new mypy errors).
