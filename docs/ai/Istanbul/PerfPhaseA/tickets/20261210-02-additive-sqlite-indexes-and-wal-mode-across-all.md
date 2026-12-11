---
id: 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all
title: Additive SQLite indexes and WAL mode across all databases
type: feature
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: in-progress
current_task: T02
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

Status: in-progress
Current task: T02

### T01: Master Migration 11, read-only v10 tolerance, JobStore WAL, and Library index
Files: `caixa/schema.py` (`MIGRATION_11`, `MIN_READ_VERSION = 10`), `caixa/master.py` (`MIN_READ_VERSION <= version <= CURRENT_VERSION` on read-only open + 30s timeout), `caixa/jobs.py` (WAL mode), `caixa/library/store.py` (`proposals_by_state_confidence` index + 30s timeout), `tests/test_perf_migrations.py` (new).
Notes: Migration 11 adds 7 `CREATE INDEX IF NOT EXISTS` indexes (`aliases_by_normalized`, `items_by_service`, `chunks_by_model`, `document_tags_by_tag`, `document_fields_by_field`, `document_runs_by_stage`, `documents_by_status`). Because Migration 11 only adds indexes, v10 boxes remain readable under `read_only=True`.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_migrations.py tests/test_master.py tests/test_library_scan.py tests/test_service_jobs.py`
- [x] done

### T02: Chattr Migration 7, WAL mode, DatabaseManager read_only, and non-destructive MailIndex indexes
Files: `tools/chattr/src/chattr/schema.py` (`MIGRATION_7`: `attachments_by_message`, `attachments_by_sha`), `tools/chattr/src/chattr/database_manager.py` (`read_only: bool = False`, `timeout=30`, WAL on writable opens), `tools/chattr/tests/test_schema.py`, `caixa/mail/index.py` (non-destructive `mails_by_sha256` & `mails_by_sender_address` + WAL + `timeout=30`), `tests/test_perf_migrations.py`.
Notes: Verify pre-Phase-A `chattr.sqlite` (v6) upgrades cleanly to v7 + WAL, `DatabaseManager(..., read_only=True)` reads v6 and v7 without mutating files, and pre-Phase-A `mail/index.sqlite` (v4 with rows) adds indexes in-place without dropping tables.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_migrations.py tests/test_mail_index.py && (cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_schema.py tests/test_store.py)`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
