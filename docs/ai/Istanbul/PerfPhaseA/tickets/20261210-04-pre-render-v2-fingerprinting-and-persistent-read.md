---
id: 20261210-04-pre-render-v2-fingerprinting-and-persistent-read
title: "Pre-render v2 fingerprinting and persistent read-only worker pool"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on:
- 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all
subtasks: []
---

## Description

Replace post-render context hashing with pre-render `"v2:"` input fingerprinting (clean break per Decision D2), filter dirty pages in the parent process before worker dispatch, and load `Renderer` + `_Relations` once per read-only worker process via a `ProcessPoolExecutor` initializer (Requirement R4).

## Acceptance criteria

- [ ] `_page_fingerprint()` hashes all inputs affecting rendered HTML (`_templates`, `PageSpec` metadata, message hashes/versions, conversations, handles, attachments + playable state, reactions, summaries, `page_links`, `identity`, `identity_documents`, `relations`) with a `"v2:"` prefix before building contexts or data islands.
- [ ] Unchanged pages skip `_message_page` / `_mail_page` / Jinja / island serialization completely.
- [ ] Clean break (D2): legacy `v1` entries in `pages.fingerprints.json` without `"v2:"` trigger a one-time redraw and record `"v2:"`; subsequent runs skip unchanged pages.
- [ ] `_draw_in_workers()` filters dirty pages in parent first, skips pool spawn when 0 or few pages are dirty, and uses `initializer=_init_worker` opening `DatabaseManager(..., read_only=True)` once per worker process.
- [ ] Explicit tests verify invalidation for every input type and byte-identical HTML output between full and incremental renders.

## Context

- Requirements: R4, D1, D2.
- Note from `Social`: `page_links` items carry `group`, `source`, `links`, and `index.html` dashboard uses `extra_sources`; `_message_page` currently calls `relations.related(spec, up)` twice (`pages.py:551,563`).
- Files: `tools/chattr/src/chattr/pages.py`, `tools/chattr/src/chattr/render.py`.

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
