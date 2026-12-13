---
id: 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all
title: Additive SQLite indexes and WAL mode across all databases
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Migration 11 (master), Migration 7 (chattr), WAL mode, read_only v10/v6 support,
  and in-place MailIndex/Library indexes
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Add strictly additive SQLite indexes and WAL journal mode across all box databases (Requirement R2) so existing boxes migrate automatically on open with zero table drops, zero re-imports, and continued `--read-only` compatibility for un-migrated boxes.

## Acceptance criteria

- [x] `caixa.sqlite` Migration 11 adds indexes on `aliases(normalized, service)`, `items(service)`, `chunks(embedding_model)`, `document_tags(tag)`, `document_fields(field, item_id)`, `document_runs(stage, item_id)`, and `documents(ocr_status, ai_status, processing_status)`.
- [x] `chattr.sqlite` Migration 7 adds indexes on `attachments(message_id)` and `attachments(sha256)`; `DatabaseManager` enables `PRAGMA journal_mode = WAL` + `timeout=30` on writable opens and supports `read_only=True` (`?mode=ro`).
- [x] `mail/index.sqlite` (`MailIndex._schema`) adds `mails(sha256)` and `mails(sender_address)` in-place without dropping existing tables, and uses WAL + `timeout=30` when writable.
- [x] `library.sqlite` adds `proposals(state, confidence DESC)` and `jobs.sqlite` enables WAL mode when writable.
- [x] Tests verify automatic upgrade from pre-Phase-A DBs (v10 master, v6 chattr, v4 mail index with rows preserved), `--read-only` opens on un-migrated DBs, and query-plan index usage.

## Context

- Requirements: R2, *Data model*.
- Files: `caixa/schema.py`, `tools/chattr/src/chattr/schema.py`, `tools/chattr/src/chattr/database_manager.py`, `caixa/mail/index.py`, `caixa/library/store.py`, `caixa/jobs.py`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

### T01: Master Migration 11, read-only v10 tolerance, JobStore WAL, and Library index
Files: `caixa/schema.py` (`MIGRATION_11`, `MIN_READ_VERSION = 10`), `caixa/master.py` (`MIN_READ_VERSION <= version <= CURRENT_VERSION` on read-only open + 30s timeout), `caixa/jobs.py` (WAL mode), `caixa/library/store.py` (`proposals_by_state_confidence` index + 30s timeout), `tests/test_perf_migrations.py` (new).
Notes: Migration 11 adds 7 `CREATE INDEX IF NOT EXISTS` indexes (`aliases_by_normalized`, `items_by_service`, `chunks_by_model`, `document_tags_by_tag`, `document_fields_by_field`, `document_runs_by_stage`, `documents_by_status`). Because Migration 11 only adds indexes, v10 boxes remain readable under `read_only=True`.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_migrations.py tests/test_master.py tests/test_library_scan.py tests/test_service_jobs.py`
- [x] done

### T02: Chattr Migration 7, WAL mode, DatabaseManager read_only, and non-destructive MailIndex indexes
Files: `tools/chattr/src/chattr/schema.py` (`MIGRATION_7`: `attachments_by_message`, `attachments_by_sha`), `tools/chattr/src/chattr/database_manager.py` (`read_only: bool = False`, `timeout=30`, WAL on writable opens), `tools/chattr/tests/test_schema.py`, `caixa/mail/index.py` (non-destructive `mails_by_sha256` & `mails_by_sender_address` + WAL + `timeout=30`), `tests/test_perf_migrations.py`.
Notes: Verify pre-Phase-A `chattr.sqlite` (v6) upgrades cleanly to v7 + WAL, `DatabaseManager(..., read_only=True)` reads v6 and v7 without mutating files, and pre-Phase-A `mail/index.sqlite` (v4 with rows) adds indexes in-place without dropping tables.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_migrations.py tests/test_mail_index.py && (cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_schema.py tests/test_store.py)`
- [x] done

## Completion report

- **Outcome:** Added strictly additive SQLite indexes across `caixa.sqlite` (Migration 11: 7 indexes), `chattr.sqlite` (Migration 7: 2 attachment indexes), `mail/index.sqlite` (in-place `mails_by_sha256` & `mails_by_sender_address` preserving existing rows), and `library.sqlite` (`proposals_by_state_confidence`). Enabled `PRAGMA journal_mode = WAL` and 30 s timeouts across writable `DatabaseManager`, `MailIndex`, `JobStore`, and `Library`, added `DatabaseManager(..., read_only=True)`, and allowed un-migrated v10 masters to open under `Master(..., read_only=True)` (`MIN_READ_VERSION = 10`).
- **Files:** `caixa/schema.py`, `caixa/master.py`, `caixa/jobs.py`, `caixa/library/store.py`, `caixa/mail/index.py`, `tools/chattr/src/chattr/schema.py`, `tools/chattr/src/chattr/database_manager.py`, `tools/chattr/tests/test_schema.py`, `tests/test_perf_migrations.py`.
- **Errors:** In `caixa/mail/index.py`, `mails_by_sender` already existed on `(source_id, sender_address)`, so the new single-column index is named `mails_by_sender_address`. Updated pinned `CURRENT_VERSION == 6` -> `7` in `tools/chattr/tests/test_schema.py` consistent with earlier Chattr migrations.
- **Verify:** `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_migrations.py tests/test_master.py tests/test_library_scan.py tests/test_service_jobs.py tests/test_service_box.py tests/test_social_schema.py` (89 passed); `tests/test_perf_migrations.py tests/test_mail_index.py tests/test_mail_scale.py tests/test_documents_schema.py tests/test_identities_schema.py tests/test_textsearch.py tests/test_social_schema.py` (46 passed, 1 deselected); `(cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_schema.py tests/test_store.py)` (11 passed); `mypy` unchanged at 41 baseline errors (0 errors in Chattr edits).

## Review

2026-12-10, in session. **Verdict: clean.** Additive indexes only, zero table drops, `read_only=True` verified on un-migrated v10 `caixa.sqlite` and v6 `chattr.sqlite`, query plans verified with `EXPLAIN QUERY PLAN`, RED -> GREEN in both tasks, Chattr stays standalone.

## Notes

- **2026-12-10:** T01 + T02 completed and verified. Ready for Ticket 3 (`20261210-03`).
