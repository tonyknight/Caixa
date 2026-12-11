---
id: 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all
title: "Additive SQLite indexes and WAL mode across all databases"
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

Add strictly additive SQLite indexes and WAL journal mode across all box databases (Requirement R2) so existing boxes migrate automatically on open with zero table drops, zero re-imports, and continued `--read-only` compatibility for un-migrated boxes.

## Acceptance criteria

- [ ] `caixa.sqlite` Migration 11 adds indexes on `aliases(normalized, service)`, `items(service)`, `chunks(embedding_model)`, `document_tags(tag)`, `document_fields(field, item_id)`, `document_runs(stage, item_id)`, and `documents(ocr_status, ai_status, processing_status)`.
- [ ] `chattr.sqlite` Migration 7 adds indexes on `attachments(message_id)` and `attachments(sha256)`; `DatabaseManager` enables `PRAGMA journal_mode = WAL` + `timeout=30` on writable opens and supports `read_only=True` (`?mode=ro`).
- [ ] `mail/index.sqlite` (`MailIndex._schema`) adds `mails(sha256)` and `mails(sender_address)` in-place without dropping existing tables, and uses WAL + `timeout=30` when writable.
- [ ] `library.sqlite` adds `proposals(state, confidence DESC)` and `jobs.sqlite` enables WAL mode when writable.
- [ ] Tests verify automatic upgrade from pre-Phase-A DBs (v10 master, v6 chattr, v4 mail index with rows preserved), `--read-only` opens on un-migrated DBs, and query-plan index usage.

## Context

- Requirements: R2, *Data model*.
- Files: `caixa/schema.py`, `tools/chattr/src/chattr/schema.py`, `tools/chattr/src/chattr/database_manager.py`, `caixa/mail/index.py`, `caixa/library/store.py`, `caixa/jobs.py`.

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
