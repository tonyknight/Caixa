---
id: 20261210-09-web-server-single-read-caching-and-compression
title: "Web server single-read, caching, and compression"
type: feature
priority: medium
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

Optimize `caixa/web.py` serving paths (Requirement R9): eliminate double file reads in `_box_file()`, cache `page_scripts()` in `_box_page()`, and add `ETag`/`304 Not Modified`, `Cache-Control: no-cache`, and `gzip` compression for static/box assets.

## Acceptance criteria

- [ ] `_box_file()` resolves file path/MIME without calling `browse.file`'s eager 2 MB UTF-8 content read.
- [ ] `_box_page()` caches loaded `page_scripts()` in memory, refreshing automatically when script mtimes change.
- [ ] `/box/*` and `/app/*` static responses emit `ETag`, return `304 Not Modified` on matching `If-None-Match`, use `Cache-Control: no-cache` (keeping `no-store` on `/api/caixa/*`), and gzip-compress eligible non-Range responses when `Accept-Encoding: gzip` is sent.

## Context

- Requirements: R9.
- Files: `caixa/web.py`, `caixa/service.py`.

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
