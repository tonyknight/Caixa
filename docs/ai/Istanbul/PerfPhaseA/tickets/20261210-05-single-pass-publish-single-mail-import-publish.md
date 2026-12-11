---
id: 20261210-05-single-pass-publish-single-mail-import-publish
title: Single-pass publish, single mail-import publish, and SQLite stats
type: feature
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on:
- 20261210-04-pre-render-v2-fingerprinting-and-persistent-read
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

Eliminate redundant full-archive `Renderer` builds and duplicate document/index redraws inside `_Chattr._publish()`, avoid publishing twice during mail imports with summaries enabled, and read `attachments.size` from `chattr.sqlite` in `_stats()` instead of calling `stat()` per file on disk (Requirement R5).

## Acceptance criteria

- [ ] `commands.publish()` returns `{message_id: spec.path}` and `page_count` on `Published` (and supports `draw_index: bool = True`).
- [ ] `_Chattr._publish()` instantiates `Renderer(db)` once (not 3x) and calls `draw_documents(box)` once (not 2x).
- [ ] `Service._mail_import()` with summaries runs `summarize` before a single final `_publish()` (guaranteed to draw pages even if summaries fail or are cancelled).
- [ ] `pages.py:_stats()` sums `att["size"]` from SQLite without calling `Path.stat()` on disk when populated (falling back only if `size IS NULL`).

## Context

- Requirements: R5.
- Files: `tools/chattr/src/chattr/commands.py`, `tools/chattr/src/chattr/pages.py`, `caixa/collectors/chattr.py`, `caixa/service.py`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: in-progress
Current task: T02

### T01: Single-pass publish across Chattr commands and _Chattr._publish()
Files: `tools/chattr/src/chattr/pages.py`, `tools/chattr/src/chattr/commands.py`, `caixa/collectors/chattr.py`, `tests/test_perf_publish.py` (new).
Notes: Add `draw_index: bool = True` to `render_pages()` (still keeping `index.html` in `written` for `_forget_old_pages` when `False`). Add `message_pages`, `page_count`, and `renderer` fields to `commands.Published`; add `draw_index: bool = True` to `commands.publish()` and `renderer: Optional[Renderer] = None` to `commands.publish_index()`. In `_Chattr._publish()`, pass `draw_index=False`, remove duplicate `self._document_pages(box)` and redundant `Renderer(db)` reopen, and pass `published.renderer` to `_draw_index()` once after `sync_chattr`.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_publish.py tests/test_social_pages.py tests/test_documents_pages.py`
- [x] done

### T02: Single mail-import publish with summaries and SQLite attachments.size in _stats()
Files: `caixa/collectors/chattr.py`, `caixa/service.py`, `tools/chattr/src/chattr/pages.py`, `tests/test_perf_publish.py`, `tools/chattr/tests/test_render_pages.py`.
Notes: Add `"publish"` option (`True` default) / `_sync_only()` and `publish_box()` to `_Chattr`; in `Service._mail_import()`, when summaries are wanted & ready and collector supports `publish_box()`, run `collector.run(..., {"publish": False})`, `record_mail`, `_summarize(..., refresh=False)` inside `try`, and single `collector.publish_box()` in `finally` before `undo.finish`. In `pages.py:_stats()`, sum SQLite `attachment["size"]` (deduplicated by `storage_path`) when `size is not None`, falling back to `site._file` + `stat().st_size` only when `size is None`.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_publish.py tests/test_mail_service.py tests/test_summaries.py tests/test_undo.py && (cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_render_pages.py tests/test_render_unchanged.py tests/test_commands.py) && .venv/bin/python -m mypy --python-version 3.12 tools/chattr/src/chattr/pages.py tools/chattr/src/chattr/commands.py`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.

### 2026-12-10
Completed T01: single-pass publish across Chattr commands and _Chattr._publish() (45 Caixa + 7 Chattr tests passed, 0 mypy errors).
