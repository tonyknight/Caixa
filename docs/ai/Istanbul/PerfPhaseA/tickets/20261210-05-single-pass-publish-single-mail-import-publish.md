---
id: 20261210-05-single-pass-publish-single-mail-import-publish
title: "Single-pass publish, single mail-import publish, and SQLite stats"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on:
- 20261210-04-pre-render-v2-fingerprinting-and-persistent-read
subtasks: []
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

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
