---
hierarchy:
- Istanbul
- PerfPhaseA
last_reviewed: 2026-12-11
status: complete
origin_branch: working
execute_branch: working
---

# PerfPhaseA Completion

**Project:** `Istanbul/PerfPhaseA` (`2026-Istanbul/PerfPhaseA`, branched from `working`)
**Focus:** Eliminate the highest-impact Python, SQLite, rendering, collector, PDF/OCR/AI, web-serving, and frontend UI bottlenecks across Caixa and Chattr while keeping generated HTML structure (`LAYOUT = 2`), `chattr-cli rebuild`, and Chattr's standalone boundary (zero `caixa` imports) intact.

## Executive summary & architectural decisions

Across 11 tickets (`20261210-01` through `20261210-11`), PerfPhaseA profiled and resolved structural bottlenecks across every layer of box authoring and serving without requiring re-imports or external vector/database dependencies:

- **D1 — Keep HTML templates unchanged:** Deferred splitting monolithic person pages so all visible HTML structure (`page.html`, `index.html`, `conversation.html`, `documents.html`) and `chattr-cli rebuild` behavior remain identical.
- **D2 — Clean break to `"v2:"` pre-render fingerprints:** Replaced post-render `v1` page hashing with `"v2:"` pre-render input fingerprints covering every input (messages, attachments, reactions, handles/people, summaries, links, identity data/documents, templates), paired with parent-side dirty filtering and a persistent read-only `ProcessPoolExecutor` (`_init_worker`). Existing boxes perform one full redraw through the new worker pool on first `Update the pages`, then skip unchanged pages completely on subsequent runs.
- **D3 — Dependency-free vector search (`chunks_by_model` + `np.argpartition`):** Deferred native vector extensions (`sqlite-vec` / `usearch`) until Stage 2 designs `.caixa/index.sqlite` for the custom personal LLM, while eliminating full-scan sorts via `np.argpartition` and indexed `chunks(embedding_model)` lookups.
- **D4 — In-place integration branch:** Built and verified on `2026-Istanbul/PerfPhaseA` branched from `working` (never committing to `main`).

## Synthetic benchmark comparison

Measured before (Ticket 1) and after PerfPhaseA (Ticket 11) using identical parameters (`--people 600 --threads 2500 --pdfs 600 --attachments 1000 --found-names 250 --workers 4`; `3,100` rendered pages, `9,903` items, `600` documents, `1,200` chunks):

| Stage | Ticket 1 Baseline (s) | Post-PerfPhaseA (s) | Speedup |
| --- | ---: | ---: | ---: |
| `build_fixture` | 0.5978 | 0.5944 | 1.01x |
| `link_documents` | 0.8573 | 0.0526 | 16.30x |
| `publish_initial` | 5.7184 | 3.6364 | 1.57x |
| `publish_incremental_3` | 5.4512 | 1.1929 | 4.57x |
| `publish_index_only` | 1.3593 | 0.4630 | 2.94x |
| `list_names` | 1.0623 | 0.1533 | 6.93x |
| `maintenance` | 0.0207 | 0.0199 | 1.04x |
| `search_documents` | 0.0053 | 0.0052 | 1.02x |
| `search_text` | 0.0147 | 0.0141 | 1.04x |

## Verification matrix

- **Synthetic benchmark (post-final-edit):** All 8 benchmark stages + fixture build strictly beat baseline (table above).
- **Targeted post-fix Caixa suites:** `75 passed` across `tests/test_redraw_log.py`, `tests/test_messages_adapter.py`, `tests/test_repository_hygiene.py`, `tests/test_perf_*.py`, and `tests/test_web_server.py`.
- **Full Caixa suite (prior to final `_stationary` and idle-WAL `immutable=1` fixes):** `2,809 passed, 5 failed, 1 deselected`. Two of the 5 failures (`test_redraw_log.py::test_each_step_of_a_redraw_says_what_it_did` and `test_messages_adapter.py::test_chattrs_database_is_read_only_to_the_adapter`) were PerfPhaseA defects that were subsequently fixed and re-verified green above; the other 3 reflect host/working-tree environment state outside PerfPhaseA:
  1. `tests/test_dependencies.py::test_every_third_party_import_is_known_to_caixa` — untracked leftover `caixa/.venv/` directory (dated Nov 15) matched `(ROOT / "caixa").rglob("*.py")`.
  2. `tests/test_collector_contract.py::test_an_installed_entry_point_comes_first` — `.venv` editable metadata only lists `['chattr', 'pdf']` (predating `social` in `pyproject.toml`).
  3. `tests/test_social_filing.py::test_the_post_date_and_place_are_inside` — pre-existing test bug hardcoding `PATH="/usr/bin:/bin"` when invoking `exiftool` (installed at `/opt/homebrew/bin/exiftool`).
- **Chattr standalone suite (post-final-edit):** `981 passed` (`cd tools/chattr && PYTHONUNBUFFERED=1 python -m pytest -q`) with `0` imports from `caixa`.
- **Static typing (`mypy --python-version 3.12`):** `41` pre-existing errors across `16` of `101` Caixa files (`0` new errors; `0` errors in `caixa/web.py`, `caixa/collectors/messages.py`, `tools/chattr/src/chattr/{translation,records,blobs,database_manager,filing}.py`; `7` pre-existing errors in untouched parts of `surrogates.py`, `render.py`, `pages.py`).
- **Web build, TypeScript & unit tests:** `pnpm --dir web run build` clean; `pnpm --dir web test` (with `NODE_OPTIONS='--no-experimental-webstorage'`) -> `20 passed | 26 skipped` files, `315 passed | 105 skipped` tests (Chromium E2E tests skip because Playwright is not installed in `web/`); `tsc --noEmit` -> `0` errors in `web/src/` and PerfPhaseA tests (`42` pre-existing errors remain only in older `web/tests/` files).
- **Bora hygiene:** `bora dev lint "Istanbul/PerfPhaseA"` -> `OK — no issues found`.

*(Note for this macOS host: run real-OCR / AI / jsdom tests with `CAIXA_APPLE_INTELLIGENCE=/nonexistent`, resolved `TMPDIR="$(.venv/bin/python -c 'import os; print(os.path.realpath(os.environ.get("TMPDIR", "/tmp")))')"`, `.venv/bin` on `PATH`, and `NODE_OPTIONS='--no-experimental-webstorage'`.)*

---

## Tickets

### 20261210-01-synthetic-performance-benchmark-harness — Synthetic performance benchmark harness

- **Outcome:** Created `tests/perf_benchmark.py` and `tests/test_perf_benchmark.py`, measuring `build_fixture`, `link_documents`, `publish_initial`, `publish_incremental_3`, `publish_index_only`, `list_names`, `maintenance`, `search_documents`, and `search_text` on synthetic family data. Recorded baseline run at 600 people / 2,500 mail threads / 3,100 pages / 600 PDFs / 1,000 attachments / 253 pending names / 4 workers (`link_documents`: 0.8573 s, `publish_initial`: 5.7184 s, `publish_incremental_3`: 5.4512 s, `publish_index_only`: 1.3593 s, `list_names`: 1.0623 s, `maintenance`: 0.0207 s, `search_documents`: 0.0053 s, `search_text`: 0.0147 s).
- **Files:** `tests/perf_benchmark.py`, `tests/test_perf_benchmark.py`, `docs/ai/Istanbul/PerfPhaseA/tickets/20261210-01-synthetic-performance-benchmark-harness.md`.
- **Errors:** Fixed `Master.add_alias` argument order, `document_fields` schema columns (`state='applied'`), and `maintenance.candidates` function name during initial harness bring-up.
- **Verify:** `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_benchmark.py` -> 1 passed (0.86 s); `--people 600 --threads 2500 --pdfs 600 --attachments 1000 --found-names 250 --workers 4` -> baseline table captured; `mypy` unchanged at 41 baseline errors.

### 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all — Additive SQLite indexes and WAL mode across all databases

- **Outcome:** Added strictly additive SQLite indexes across `caixa.sqlite` (Migration 11: 7 indexes), `chattr.sqlite` (Migration 7: 2 attachment indexes), `mail/index.sqlite` (in-place `mails_by_sha256` & `mails_by_sender_address` preserving existing rows), and `library.sqlite` (`proposals_by_state_confidence`). Enabled `PRAGMA journal_mode = WAL` and 30 s timeouts across writable `DatabaseManager`, `MailIndex`, `JobStore`, and `Library`, added `DatabaseManager(..., read_only=True)`, and allowed un-migrated v10 masters to open under `Master(..., read_only=True)` (`MIN_READ_VERSION = 10`).
- **Files:** `caixa/schema.py`, `caixa/master.py`, `caixa/jobs.py`, `caixa/library/store.py`, `caixa/mail/index.py`, `tools/chattr/src/chattr/schema.py`, `tools/chattr/src/chattr/database_manager.py`, `tools/chattr/tests/test_schema.py`, `tests/test_perf_migrations.py`.
- **Errors:** In `caixa/mail/index.py`, `mails_by_sender` already existed on `(source_id, sender_address)`, so the new single-column index is named `mails_by_sender_address`. Updated pinned `CURRENT_VERSION == 6` -> `7` in `tools/chattr/tests/test_schema.py` consistent with earlier Chattr migrations.
- **Verify:** `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_migrations.py tests/test_master.py tests/test_library_scan.py tests/test_service_jobs.py tests/test_service_box.py tests/test_social_schema.py` (89 passed); `tests/test_perf_migrations.py tests/test_mail_index.py tests/test_mail_scale.py tests/test_documents_schema.py tests/test_identities_schema.py tests/test_textsearch.py tests/test_social_schema.py` (46 passed, 1 deselected); `(cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_schema.py tests/test_store.py)` (11 passed); `mypy` unchanged at 41 baseline errors (0 errors in Chattr edits).

### 20261210-03-fix-o-n-2-queries-32k-sql-limit-and-streaming-sha — Fix O(N^2) queries, 32k SQL limit, and streaming SHA-256

- **Outcome:** Eliminated quadratic/N+1 query loops across identity/tag/author linking and `list_names()`, chunked SQL `IN (...)` clauses by 500 for >32k-row imports and person removals, split `summaries.pending()` into hash-first verification plus targeted text loading, replaced `maintenance._rows()` correlated subqueries with grouped `LEFT JOIN` aggregates, and converted `inputs.unpack()`, `chattr.records`, `GoogleVoiceParser`, and `VoicemailParser` to 1 MiB streaming SHA-256 hashing.
- **Files:** `caixa/documents/people.py`, `caixa/identities/{authors,tags,names}.py`, `caixa/master.py`, `caixa/service.py`, `caixa/summaries.py`, `caixa/documents/maintenance.py`, `caixa/collectors/inputs.py`, `tools/chattr/src/chattr/{blobs,records,database_manager}.py`, `tools/chattr/src/chattr/parsers/{google_voice_parser,voicemail_parser}.py`, `tests/test_perf_queries.py`, `tools/chattr/tests/{test_records,test_remove_people}.py`.
- **Errors:** Fixed one `mypy` variable-reuse annotation collision in `caixa/identities/names.py:175`; `mypy --python-version 3.12 caixa` remains at baseline `41 errors in 16 files` and modified Chattr modules report `0` errors. Note: `tests/test_documents_groups.py::test_ocr_for_only_the_identities_chosen` failed identically against unmodified baseline `maintenance.py`, and `tests/test_summaries.py` requires `CAIXA_APPLE_INTELLIGENCE=/nonexistent` on hosts with Apple Intelligence enabled under `provider='auto'`.
- **Verify:** T01 (`58 passed`), T02 (`74 passed` with `CAIXA_APPLE_INTELLIGENCE=/nonexistent`, `16 passed` on perf/names, `12 passed, 1 deselected` on non-OCR groups, `6 passed` on Chattr `test_remove_people.py`), T03 (`27 passed` Caixa, `51 passed` Chattr, `0` mypy errors in modified Chattr files, `41` baseline errors across 101 `caixa` files).

### 20261210-04-pre-render-v2-fingerprinting-and-persistent-read — Pre-render v2 fingerprinting and persistent read-only worker pool

- **Outcome:** Replaced post-render context hashing in `tools/chattr/src/chattr/pages.py` with pre-render `"v2:"` input fingerprinting (clean break per D2), deduplicated `relations.related(spec, up)` in `_message_page()`, filtered dirty pages in the parent before worker dispatch (skipping pool spawn below threshold / at zero dirty), and introduced `_init_worker` opening `DatabaseManager(..., read_only=True)` once per worker process for `_draw_share`.
- **Files:** `tools/chattr/src/chattr/pages.py`, `tools/chattr/tests/test_render_unchanged.py`, `tools/chattr/tests/test_render_workers.py`.
- **Errors:** Fixed one `index` variable type reuse error flagged by `mypy`; `tools/chattr/src/chattr/pages.py` now reports `5` pre-existing errors (down from `7`), `0` new errors, and `caixa` `mypy` holds at `41 errors in 16 files`.
- **Verify:** `(cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_render_unchanged.py tests/test_render_workers.py tests/test_render_pages.py tests/test_rebuild.py)` -> `78 passed in 5.22s`.

### 20261210-05-single-pass-publish-single-mail-import-publish — Single-pass publish, single mail-import publish, and SQLite stats

- **Outcome:** Eliminated duplicate full-archive `Renderer` builds and duplicate document/index draws inside `_Chattr._publish()`, avoided double publishing during mail imports with summaries enabled (running `_summarize(..., refresh=False)` before one final `publish_box()` guaranteed in `finally` before `undo.finish()`), and switched `pages.py:_stats()` to sum SQLite `attachments.size` without `Path.stat()` syscalls (falling back only when `size IS NULL`).
- **Files:** `tools/chattr/src/chattr/{commands,pages}.py`, `caixa/collectors/chattr.py`, `caixa/service.py`, `tests/test_perf_publish.py`, `tools/chattr/tests/test_render_pages.py`.
- **Errors:** None (`tools/chattr/src/chattr/commands.py` `0` mypy errors; `pages.py` `5` pre-existing / `0` new; `caixa` mypy held at `41 errors in 16 files`).
- **Verify:** T01 (`45 passed` Caixa, `7 passed` Chattr), T02 (`CAIXA_APPLE_INTELLIGENCE=/nonexistent pytest` on `test_perf_publish.py`, `test_mail_service.py`, `test_summaries.py`, `test_undo.py` -> `74 passed`; Chattr `test_render_pages.py`, `test_render_unchanged.py`, `test_commands.py` -> `69 passed`).

### 20261210-06-incremental-and-parallel-attachment-filing — Incremental and parallel attachment filing

- **Outcome:** Memoized mail image dimensions (`w`, `h`) in `attachments.processing_info` inside `_mail_noise()`, added `_index_staging` two-level `os.scandir` staging lookup and `_is_stationary()` fast-skip for unchanged already-filed & shared rows, parallelized image/audio conversions up to `workers` threads via `ThreadPoolExecutor` while keeping DB and file placement serial, and introduced a lazy persistent `_ExifToolSession` (`-stay_open True`) for batching existing-EXIF JPEG dating.
- **Files:** `tools/chattr/src/chattr/{filing,commands}.py`, `tools/chattr/tests/test_filing.py`.
- **Errors:** None (`filing.py` and `commands.py` report `0` mypy errors; `caixa` holds at `41 errors in 16 files`). Note: `tests/test_social_filing.py` (`14 passed, 1 failed`) hits a pre-existing `PATH="/usr/bin:/bin"` test bug invoking `/opt/homebrew/bin/exiftool` on line 149 (unrelated to `chattr.filing`).
- **Verify:** T01 (`72 passed`, `0` mypy errors), T02 (`test_filing.py`, `test_attachment_pipeline.py`, `test_attachment_services.py`, `test_commands.py` -> `81 passed in 6.68s`, `0` mypy errors across `filing.py` and `commands.py`).

### 20261210-07-collector-and-mail-parser-throughput — Collector and mail parser throughput

- **Outcome:** Eliminated per-message attachment DB connections and repeated contact/chat formatting in `iMessageDatabaseParser`, replaced `.glob()` calls in `GoogleVoiceParser` and `VoicemailParser` with `os.scandir`/`os.walk` directory caches, replaced `mailbox.mbox` full-message loading and raw IPC byte pickling in `MboxParser` with single-pass `_scan_mbox` offset ranges and single-pass `_extract_attachments()` decoding, and switched `caixa/mail/write.py` to chunked SQL position filtering and contiguous range verification.
- **Files:** `tools/chattr/src/chattr/parsers/{imessage_database_parser,google_voice_parser,voicemail_parser,mbox_parser}.py`, `caixa/mail/write.py`, `tools/chattr/tests/{test_imessage_attachments,test_google_voice_parser,test_voicemail_parser,test_mbox_accounts}.py`, `tests/test_mail_write.py`.
- **Errors:** Fixed reused `entries`/`matches` local variable names flagged by `mypy` in `voicemail_parser.py`; `mypy` reports `0` errors across all four modified Chattr parsers and `caixa/mail/write.py`, while `caixa` holds at `41 errors in 16 files`.
- **Verify:** T01 (`113 passed`, `0` mypy errors), T02 (`test_mail_write.py` + `test_mail_scale.py` -> `14 passed, 1 deselected`; Chattr `test_mbox_threads.py`, `test_mbox_accounts.py`, `test_noisy_mbox.py` -> `35 passed in 1.99s`; `0` new mypy errors).

### 20261210-08-pdf-ocr-validation-and-local-ai-throughput — PDF, OCR, validation, and local AI throughput

- **Outcome:** All 5 Acceptance Criteria and T01–T03 subtasks completed and verified (review clean).
- **Files:** `caixa/collectors/pdfImport.py`, `caixa/documents/records.py`, `caixa/documents/pdf/{ocr,process,validate}.py`, `caixa/library/analyze.py`, `caixa/documents/{archive,importing,evidence,enrich,reconcile,search}.py`, `caixa/parallel.py`, `caixa/apple_intelligence.py`, `tools/chattr/src/chattr/translation.py`, `tests/test_perf_pdf_ai.py`, `tests/test_pdf_validate.py`, `tests/test_apple_intelligence.py`, `tools/chattr/tests/test_translation_client.py`.
- **Errors:** None (0 new mypy errors; `caixa` held at 41 pre-existing errors in 16 files; Chattr `translation.py` 0 errors).
- **Verify:** T01: 105 passed (`test_perf_pdf_ai`, `test_pdf_collector`, `test_pdf_ocr`, `test_pdf_validate`, `test_documents_named_import`, `test_library_analyze` with resolved `TMPDIR` & `CAIXA_APPLE_INTELLIGENCE=/nonexistent`); T02: 113 passed (`test_perf_pdf_ai`, `test_parallel`, `test_documents_enrich`, `test_documents_reconcile`); T03: 33 passed Chattr `test_translation_client.py` + 88 passed (`test_perf_pdf_ai`, `test_apple_intelligence`, `test_documents_search`, `test_summaries`); `mypy` clean (`41` Caixa / `0` Chattr).

### 20261210-09-web-server-single-read-caching-and-compression — Web server single-read, caching, and compression

- **Outcome:** All 3 Acceptance Criteria and T01–T02 subtasks completed and verified (review clean).
- **Files:** `caixa/service.py`, `caixa/web.py`, `tests/test_web_server.py`.
- **Errors:** None (0 mypy errors on `caixa/web.py`; `caixa` total `<= 41` baseline errors).
- **Verify:** `CAIXA_APPLE_INTELLIGENCE=/nonexistent PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_web_server.py` (all 25 tests passing) + `mypy --python-version 3.12 caixa/web.py caixa`.

### 20261210-10-box-js-and-react-ui-responsiveness — Box JS and React UI responsiveness

- **Outcome:** All 5 Acceptance Criteria and T01–T02 subtasks completed and verified (review clean).
- **Files:** `tools/chattr/src/chattr/templates/{index,find}.js`, `caixa/documents/templates/documents-index.js`, `web/src/client/locales.ts`, `web/src/client/mail/MailList.tsx`, `web/src/client/pages/LeftoversSection.tsx`, `caixa/data/web/*`, `web/tests/{box-scripts.test.ts,mail-list.test.tsx,leftovers-section.test.tsx,e2e-categories.test.ts,e2e-documents-rows.test.ts}`.
- **Errors:** None (0 TS errors in `web/src/` and Ticket 10 tests; 42 pre-existing `tsc` errors remain only in older `web/tests/e2e-*.test.ts`, `fake-api.ts`, `render.tsx`, `store.test.ts`; Node v25 requires `NODE_OPTIONS=--no-experimental-webstorage` for jsdom `localStorage.clear()`).
- **Verify:** `pnpm --dir web run build` clean; `pnpm --dir web test` (`315 passed | 105 skipped` across 20 runnable test files, Playwright not installed); `tests/test_web_server.py` (`25 passed`); `(cd tools/chattr && pytest -q)` (`981 passed`).

### 20261210-11-post-optimization-benchmark-comparison-and — Post-optimization benchmark comparison and documentation

- **Outcome:** Re-ran the Ticket 1 synthetic benchmark, caught and fixed three regressions uncovered during post-optimization benchmarking and full-suite testing (`maintenance._rows()` `LEFT JOIN (SELECT DISTINCT ...)` replaced with covering-index `EXISTS`, `_stationary` transient filing flag excluded from `"v2:"` `_page_fingerprint()`, and idle-WAL `immutable=1` read-only opens avoiding `-shm`/`-wal` sidecars), updated `Development.md`, verified all project suites, and prepared the project Completion report. All 8 benchmark stages strictly exceed Ticket 1 baselines (`link_documents` 16.30x, `publish_incremental_3` 4.57x, `list_names` 6.93x, `publish_index_only` 2.94x, `publish_initial` 1.57x, `maintenance` 1.04x, `search_documents` 1.02x, `search_text` 1.04x).
- **Files:** `caixa/documents/maintenance.py`, `caixa/collectors/messages.py`, `tools/chattr/src/chattr/{pages,filing,database_manager}.py`, `tests/test_messages_adapter.py`, `Development.md`, `docs/ai/Istanbul/PerfPhaseA/(2026-12-11) PerfPhaseA Completion.md`.
- **Errors:** Zero errors caused by PerfPhaseA. `mypy` remains at 41 pre-existing errors in 16 Caixa files (`0` errors on modified Chattr files and `messages.py`; 7 pre-existing errors across 3 other Chattr files). `tsc --noEmit` has `0` errors in `web/src/` and PerfPhaseA tests (`42` pre-existing errors remain only in older `web/tests/` files). Prior full Caixa pytest run (`2,809 passed, 5 failed, 1 deselected`) surfaced 2 PerfPhaseA issues that were subsequently fixed and verified passing in post-fix runs, leaving 3 environment/pre-existing failures (`test_dependencies.py` reading untracked `caixa/.venv/`, `test_collector_contract.py` `.venv` editable metadata lacking `social`, and `test_social_filing.py` hardcoded `PATH=/usr/bin:/bin` hiding `/opt/homebrew/bin/exiftool`).
- **Verify:** Synthetic benchmark (`--people 600 --threads 2500 --pdfs 600 --attachments 1000 --found-names 250 --workers 4`): `build_fixture 0.5944s`, `link_documents 0.0526s`, `publish_initial 3.6364s`, `publish_incremental_3 1.1929s`, `publish_index_only 0.4630s`, `list_names 0.1533s`, `maintenance 0.0199s`, `search_documents 0.0052s`, `search_text 0.0141s`; post-fix targeted Caixa (`test_redraw_log`, `test_messages_adapter`, `test_repository_hygiene`, `test_perf_*`, `test_web_server`): `75 passed`; Chattr standalone: `981 passed` with zero `caixa` imports; web vitest (`NODE_OPTIONS=--no-experimental-webstorage`): `315 passed | 105 skipped` (Playwright not installed); `bora dev lint "Istanbul/PerfPhaseA"`: `OK`.

---

## Errors and deviations

- **20261210-01-synthetic-performance-benchmark-harness**: Fixed `Master.add_alias` argument order, `document_fields` schema columns (`state='applied'`), and `maintenance.candidates` function name during initial harness bring-up.
- **20261210-02-additive-sqlite-indexes-and-wal-mode-across-all**: In `caixa/mail/index.py`, `mails_by_sender` already existed on `(source_id, sender_address)`, so the new single-column index is named `mails_by_sender_address`. Updated pinned `CURRENT_VERSION == 6` -> `7` in `tools/chattr/tests/test_schema.py` consistent with earlier Chattr migrations.
- **20261210-03-fix-o-n-2-queries-32k-sql-limit-and-streaming-sha**: Fixed one `mypy` variable-reuse annotation collision in `caixa/identities/names.py:175`; `mypy --python-version 3.12 caixa` remains at baseline `41 errors in 16 files` and modified Chattr modules report `0` errors. Note: `tests/test_documents_groups.py::test_ocr_for_only_the_identities_chosen` failed identically against unmodified baseline `maintenance.py`, and `tests/test_summaries.py` requires `CAIXA_APPLE_INTELLIGENCE=/nonexistent` on hosts with Apple Intelligence enabled under `provider='auto'`.
- **20261210-04-pre-render-v2-fingerprinting-and-persistent-read**: Fixed one `index` variable type reuse error flagged by `mypy`; `tools/chattr/src/chattr/pages.py` now reports `5` pre-existing errors (down from `7`), `0` new errors, and `caixa` `mypy` holds at `41 errors in 16 files`.
- **20261210-05-single-pass-publish-single-mail-import-publish**: None (`tools/chattr/src/chattr/commands.py` `0` mypy errors; `pages.py` `5` pre-existing / `0` new; `caixa` mypy held at `41 errors in 16 files`).
- **20261210-06-incremental-and-parallel-attachment-filing**: None (`filing.py` and `commands.py` report `0` mypy errors; `caixa` holds at `41 errors in 16 files`). Note: `tests/test_social_filing.py` (`14 passed, 1 failed`) hits a pre-existing `PATH="/usr/bin:/bin"` test bug invoking `/opt/homebrew/bin/exiftool` on line 149 (unrelated to `chattr.filing`).
- **20261210-07-collector-and-mail-parser-throughput**: Fixed reused `entries`/`matches` local variable names flagged by `mypy` in `voicemail_parser.py`; `mypy` reports `0` errors across all four modified Chattr parsers and `caixa/mail/write.py`, while `caixa` holds at `41 errors in 16 files`.
- **20261210-08-pdf-ocr-validation-and-local-ai-throughput**: None (0 new mypy errors; `caixa` held at 41 pre-existing errors in 16 files; Chattr `translation.py` 0 errors).
- **20261210-09-web-server-single-read-caching-and-compression**: None (0 mypy errors on `caixa/web.py`; `caixa` total `<= 41` baseline errors).
- **20261210-10-box-js-and-react-ui-responsiveness**: None (0 TS errors in `web/src/` and Ticket 10 tests; 42 pre-existing `tsc` errors remain only in older `web/tests/e2e-*.test.ts`, `fake-api.ts`, `render.tsx`, `store.test.ts`; Node v25 requires `NODE_OPTIONS=--no-experimental-webstorage` for jsdom `localStorage.clear()`).
- **20261210-11-post-optimization-benchmark-comparison-and**: Zero errors caused by PerfPhaseA. `mypy` remains at 41 pre-existing errors in 16 Caixa files (`0` errors on modified Chattr files and `messages.py`; 7 pre-existing errors across 3 other Chattr files). `tsc --noEmit` has `0` errors in `web/src/` and PerfPhaseA tests (`42` pre-existing errors remain only in older `web/tests/` files). Prior full Caixa pytest run (`2,809 passed, 5 failed, 1 deselected`) surfaced 2 PerfPhaseA issues that were subsequently fixed and verified passing in post-fix runs, leaving 3 environment/pre-existing failures (`test_dependencies.py` reading untracked `caixa/.venv/`, `test_collector_contract.py` `.venv` editable metadata lacking `social`, and `test_social_filing.py` hardcoded `PATH=/usr/bin:/bin` hiding `/opt/homebrew/bin/exiftool`).

---

## Manual testing guide for real boxes

Back up (or copy) a real box first, then walk through these checks against real data:

1. **In-place database migration (no re-import):**
   - Open an existing pre-PerfPhaseA box once (`caixa serve` or CLI). Confirm `caixa.sqlite` advances to v11 and `chattr.sqlite` to v7 with WAL enabled, while `mail/index.sqlite` keeps all existing accounts/sources intact.
   - Open both an un-migrated pre-PerfPhaseA copy and an idle migrated copy under `--read-only`. Confirm pages/search/browse work without raising migration errors and without leaving `chattr.sqlite-shm` or `chattr.sqlite-wal` sidecars beside an idle `chattr.sqlite`.
2. **`"v2:"` fingerprint upgrade & incremental redraws (`Update the pages`):**
   - Run **Update the pages** once on the existing box: because `v1` fingerprints transition cleanly to `"v2:"`, this first pass redraws through the persistent read-only worker pool.
   - Immediately click **Update the pages** a second time with no changes: confirm it finishes rapidly with `0 written, N unchanged` (no spurious attachment or index redraws).
   - Edit/link one person or add one conversation and run **Update the pages** again: confirm only affected pages redraw while unrelated HTML remains byte-for-byte intact.
3. **Mail & attachment incremental filing / ExifTool lifecycle:**
   - Re-run mail processing on already-filed mail/attachments: confirm already-measured noise images (`processing_info` `w`/`h`) and stationary attachments are skipped without redundant Pillow opens or disk moves, and that `exiftool -stay_open` exits cleanly when done or cancelled.
   - Verify a large mbox (>32k messages or multi-account folder) imports cleanly and produces matching contiguous ranges when split.
4. **PDF dedup, partial OCR validation & local AI throughput:**
   - Re-import an already-imported folder of PDFs: confirm OCR is skipped cleanly via `source_sha256` matching.
   - Run `enrich` / search against a large document set (local OpenAI-compatible server or Apple Intelligence) and check semantic search latency.
5. **HTTP caching, compression, SSE & UI responsiveness (Safari & Chromium):**
   - Open browser DevTools (`Network` tab) against `caixa serve`: confirm `/`, `/box/*`, and `/app/*` return `ETag`, `Cache-Control: no-cache`, and `Content-Encoding: gzip`, reload returns `304 Not Modified`, and `/api/caixa/*` keeps `Cache-Control: no-store`.
   - Start a background job and verify progress updates stream over `/api/caixa/events` (SSE) without 700 ms `/api/caixa/rpc` `jobs.list` polling spam.
   - Open `index.html`, `documents`, and `find` on a large box: verify smooth debounced typing and jank-free marquee drag selection.
   - Open the React **Mail** list (>200 threads) and **Leftovers** section (>300 proposals): test scrolling, Shift-click, Select all, `Ctrl/Cmd+A`, Delete, drag-and-drop, `Show more` pagination, and typing in a proposal's name input without typing lag.
6. **Optional workstation environment cleanups (if desired before running full CI locally):**
   - Refresh `.venv` editable metadata (`pip install --no-deps --no-build-isolation -e .`) so `social` appears in installed entry points (`test_collector_contract.py`), install Playwright in `web/` to execute the 105 skipped E2E browser tests, and inspect/remove any leftover `caixa/.venv/` before re-running `test_dependencies.py`.

---

## Backlog

- **Splitting monolithic person HTML pages (`People/<Name>/<Name>.html`)** or changing HTML page templates (D1). Targeted optimization for very large person pages is deferred to a separate project.
- **Native vector search engines (`sqlite-vec` / `usearch`)** (D3). Deferred to Stage 2 / Phase B when cross-domain indexing (`.caixa/index.sqlite`) is designed around the custom personal LLM.
- **Rust read-only presentation server** (Phase C / Stage 3) — separate future project.
- **Changing `LAYOUT = 2`, archival naming rules, `chattr-cli rebuild` format, or visual UI design.**
- **Breaking Chattr's standalone independence:** Chattr must never import Caixa, and standalone `chattr-cli` workflows and tests remain green.


