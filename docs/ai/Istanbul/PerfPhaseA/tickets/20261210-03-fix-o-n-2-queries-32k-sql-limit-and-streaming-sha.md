---
id: 20261210-03-fix-o-n-2-queries-32k-sql-limit-and-streaming-sha
title: Fix O(N^2) queries, 32k SQL limit, and streaming SHA-256
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: All R3 query, SQL limit, and streaming SHA-256 work complete
parent:
depends_on: []
subtasks: []
plan_status: done
current_task:
---
## Description

Eliminate quadratic/N+1 query loops, the >32,766 SQL variable limit crash in large mail imports, eager full-box text loading in `summaries.pending()`, and full-file `read_bytes()` SHA-256 OOM hazards (Requirement R3).

## Acceptance criteria

- [x] `sync_authors`, `sync_tags`, and `identities.names.list_names()` load/fold identity and alias lookup maps once per call (plus batched `aliases` and shared-item queries); `Service` people methods avoid full-table rescans inside loops.
- [x] `Service._mail_import()` chunks `position IN (...)` by 500 (tested past 32,766 positions); `DatabaseManager.remove_people()` chunks handle lists by 500.
- [x] `caixa/summaries.py:pending()` checks thread hashes using only `(thread_key, item_id)` first and fetches `items.text` only for threads actually needing summaries.
- [x] `caixa/documents/maintenance.py:_rows()` replaces per-document correlated subqueries with grouped `LEFT JOIN` / CTE aggregates and hoists filter set construction out of the row loop.
- [x] `inputs.unpack()`, `chattr/records.py`, `google_voice_parser.py`, and `voicemail_parser.py` stream SHA-256 in fixed chunks instead of calling `read_bytes()`.

## Context

- Requirements: R3.
- Files: `caixa/documents/people.py`, `caixa/identities/{authors,tags,names}.py`, `caixa/service.py`, `caixa/summaries.py`, `caixa/documents/maintenance.py`, `caixa/collectors/inputs.py`, `tools/chattr/src/chattr/{database_manager,records}.py`, `tools/chattr/src/chattr/parsers/{google_voice_parser,voicemail_parser}.py`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task:

### T01: Single-pass identity/tag linking, batched list_names, and Service people loops
Files: `caixa/documents/people.py`, `caixa/identities/authors.py`, `caixa/identities/tags.py`, `caixa/identities/names.py`, `caixa/master.py`, `caixa/service.py`, `tests/test_perf_queries.py` (new).
Notes: Build folded name/alias map once per `sync_authors`/`sync_tags` pass; pre-load `found_names` once; batch `aliases` and shared-item queries in `identities/names.py` with precomputed folded/bare/username maps; add `found_id` filter to `list_names` and `person_id` filter to `Master.summary()`; hoist `master.aliases()`/`master.people()` out of loops in `Service.people_delete`/`people_categorize`.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_queries.py tests/test_identities_authors.py tests/test_identities_tags.py tests/test_identities_names.py tests/test_service_people.py tests/test_social_people.py`
- [x] done

### T02: Chunked SQL IN (>32k variables), two-step summaries.pending, and grouped maintenance._rows
Files: `caixa/service.py` (`_mail_import`), `tools/chattr/src/chattr/database_manager.py` (`remove_people`), `caixa/summaries.py` (`pending`), `caixa/documents/maintenance.py` (`_rows`, `_keeps`), `tests/test_perf_queries.py`, `tools/chattr/tests/test_remove_people.py`.
Notes: Slice `IN (...)` parameters in chunks of 500; in `summaries.pending()` check `(thread_key, item_id)` hashes first and load `items.text` only for pending threads; replace `maintenance._rows()` correlated subqueries with grouped `LEFT JOIN` subqueries and hoist filter sets outside `_keeps()`.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_queries.py tests/test_summaries.py tests/test_documents_maintenance.py tests/test_documents_groups.py tests/test_mail_service.py && (cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_remove_people.py)`
- [x] done

### T03: Streaming chunked SHA-256 across zip unpack and Chattr attachment parsers
Files: `caixa/collectors/inputs.py`, `tools/chattr/src/chattr/blobs.py`, `tools/chattr/src/chattr/records.py`, `tools/chattr/src/chattr/parsers/google_voice_parser.py`, `tools/chattr/src/chattr/parsers/voicemail_parser.py`, `tests/test_perf_queries.py`, `tools/chattr/tests/test_records.py`.
Notes: Replace `Path.read_bytes()` with streaming 1 MiB chunk SHA-256 (`sha256_file`) and `blobs.store_file_by_hash` where staging files from disk.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_queries.py tests/test_input_diagnostics.py && (cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_records.py tests/test_google_voice_parser.py tests/test_voicemail_parser.py tests/test_blobs_race.py)`
- [x] done

## Completion report

- **Outcome:** Eliminated quadratic/N+1 query loops across identity/tag/author linking and `list_names()`, chunked SQL `IN (...)` clauses by 500 for >32k-row imports and person removals, split `summaries.pending()` into hash-first verification plus targeted text loading, replaced `maintenance._rows()` correlated subqueries with grouped `LEFT JOIN` aggregates, and converted `inputs.unpack()`, `chattr.records`, `GoogleVoiceParser`, and `VoicemailParser` to 1 MiB streaming SHA-256 hashing.
- **Files:** `caixa/documents/people.py`, `caixa/identities/{authors,tags,names}.py`, `caixa/master.py`, `caixa/service.py`, `caixa/summaries.py`, `caixa/documents/maintenance.py`, `caixa/collectors/inputs.py`, `tools/chattr/src/chattr/{blobs,records,database_manager}.py`, `tools/chattr/src/chattr/parsers/{google_voice_parser,voicemail_parser}.py`, `tests/test_perf_queries.py`, `tools/chattr/tests/{test_records,test_remove_people}.py`.
- **Errors:** Fixed one `mypy` variable-reuse annotation collision in `caixa/identities/names.py:175`; `mypy --python-version 3.12 caixa` remains at baseline `41 errors in 16 files` and modified Chattr modules report `0` errors. Note: `tests/test_documents_groups.py::test_ocr_for_only_the_identities_chosen` failed identically against unmodified baseline `maintenance.py`, and `tests/test_summaries.py` requires `CAIXA_APPLE_INTELLIGENCE=/nonexistent` on hosts with Apple Intelligence enabled under `provider='auto'`.
- **Verify:** T01 (`58 passed`), T02 (`74 passed` with `CAIXA_APPLE_INTELLIGENCE=/nonexistent`, `16 passed` on perf/names, `12 passed, 1 deselected` on non-OCR groups, `6 passed` on Chattr `test_remove_people.py`), T03 (`27 passed` Caixa, `51 passed` Chattr, `0` mypy errors in modified Chattr files, `41` baseline errors across 101 `caixa` files).
- **Review:** Clean (no `caixa` imports in `tools/chattr/src/`, diff scoped strictly to Ticket 3 acceptance criteria).

## Notes

Append-only running log. Each entry dated.

### 2026-12-10
Completed T02: chunked SQL IN (500/batch), two-step summaries.pending(), grouped maintenance._rows() + hoisted _keeps() sets; mypy baseline held at 41.

### 2026-12-10
Completed T03 & review clean: streaming chunked SHA-256 across unpack/records/parsers; all Ticket 3 acceptance criteria met and verified.
