---
id: 20261210-03-fix-o-n-2-queries-32k-sql-limit-and-streaming-sha
title: "Fix O(N^2) queries, 32k SQL limit, and streaming SHA-256"
type: feature
priority: high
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

Eliminate quadratic/N+1 query loops, the >32,766 SQL variable limit crash in large mail imports, eager full-box text loading in `summaries.pending()`, and full-file `read_bytes()` SHA-256 OOM hazards (Requirement R3).

## Acceptance criteria

- [ ] `sync_authors`, `sync_tags`, and `identities.names.list_names()` load/fold identity and alias lookup maps once per call (plus batched `aliases` and shared-item queries); `Service` people methods avoid full-table rescans inside loops.
- [ ] `Service._mail_import()` chunks `position IN (...)` by 500 (tested past 32,766 positions); `DatabaseManager.remove_people()` chunks handle lists by 500.
- [ ] `caixa/summaries.py:pending()` checks thread hashes using only `(thread_key, item_id)` first and fetches `items.text` only for threads actually needing summaries.
- [ ] `caixa/documents/maintenance.py:_rows()` replaces per-document correlated subqueries with grouped `LEFT JOIN` / CTE aggregates and hoists filter set construction out of the row loop.
- [ ] `inputs.unpack()`, `chattr/records.py`, `google_voice_parser.py`, and `voicemail_parser.py` stream SHA-256 in fixed chunks instead of calling `read_bytes()`.

## Context

- Requirements: R3.
- Files: `caixa/documents/people.py`, `caixa/identities/{authors,tags,names}.py`, `caixa/service.py`, `caixa/summaries.py`, `caixa/documents/maintenance.py`, `caixa/collectors/inputs.py`, `tools/chattr/src/chattr/{database_manager,records}.py`, `tools/chattr/src/chattr/parsers/{google_voice_parser,voicemail_parser}.py`.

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
