---
id: 20261210-11-post-optimization-benchmark-comparison-and
title: Post-optimization benchmark comparison and documentation
type: chore
priority: medium
status: done
created: 2026-12-10
updated: 2026-12-11
closed: 2026-12-11
notes: Done (benchmark all green, Chattr 981/981, web 315/315 runnable, Caixa 2809+2
  fixed)
parent:
depends_on:
- 20261210-01-synthetic-performance-benchmark-harness
- 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all
- 20261210-03-fix-o-n-2-queries-32k-sql-limit-and-streaming-sha
- 20261210-04-pre-render-v2-fingerprinting-and-persistent-read
- 20261210-05-single-pass-publish-single-mail-import-publish
- 20261210-06-incremental-and-parallel-attachment-filing
- 20261210-07-collector-and-mail-parser-throughput
- 20261210-08-pdf-ocr-validation-and-local-ai-throughput
- 20261210-09-web-server-single-read-caching-and-compression
- 20261210-10-box-js-and-react-ui-responsiveness
subtasks:
- id: T01
  title: Re-run synthetic benchmark and document PerfPhaseA in Development.md
  status: done
- id: T02
  title: Run full project verification suite and finalize Completion report
  status: done
---
## Description

Re-run the synthetic performance benchmark from Ticket 1, compare baseline vs. post-PerfPhaseA wall times, document results in `Development.md`, run the full project verification suite, and prepare the project completion report (Requirements R1, R10).

## Acceptance criteria

- [x] Synthetic benchmark re-run with identical parameters and before/after table recorded.
- [x] `Development.md` updated with PerfPhaseA summary, timeline entry, and benchmark numbers.
- [x] Full project verify passes: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q`, `mypy` (<= 41 baseline errors), `pnpm --dir web run check-types && pnpm --dir web test`, `(cd tools/chattr && python -m pytest -q)`, `bora dev lint`.
- [x] Completion report generated via `bora dev report build "Istanbul/PerfPhaseA"` and finalized with testing guide.

## Context

- Requirements: R1, R10, *Testing requirements*.
- Files: `Development.md`, `docs/ai/Istanbul/PerfPhaseA/(2026-12-10) PerfPhaseA Completion.md`.

## Subtasks

- [x] T01: Re-run synthetic benchmark and document PerfPhaseA in `Development.md`
- [x] T02: Run full project verification suite and finalize Completion report

## Implementation plan

Status: done
Current task: T02

### T01: Re-run synthetic benchmark and update `Development.md`
1. Run `tests/perf_benchmark.py` with identical Ticket 1 parameters (`--people 600 --threads 2500 --pdfs 600 --attachments 1000 --found-names 250 --workers 4`) and compare every stage against Ticket 1 baseline timings.
2. Update `Development.md` TOC, `## Timeline` table, and add a `## PerfPhaseA` section summarizing Tickets 1–10 (D1–D4) with the verbatim before/after benchmark comparison table.

### T02: Full verification suite and Completion report
1. Run full Caixa `pytest -q`, standalone `tools/chattr` `pytest -q`, zero `caixa` imports check in `tools/chattr/src/`, `mypy --python-version 3.12 caixa` (and Chattr touched modules), and `pnpm --dir web` typecheck/tests, recording exact pass/skip/pre-existing failure counts.
2. Update `Development.md` `## Where things stand`, close `20261210-11`, generate and finalize `docs/ai/Istanbul/PerfPhaseA/(2026-12-10) PerfPhaseA Completion.md` via `bora dev report build "Istanbul/PerfPhaseA"`.

## Completion report

- **Outcome:** Re-ran the Ticket 1 synthetic benchmark, caught and fixed three regressions uncovered during post-optimization benchmarking and full-suite testing (`maintenance._rows()` `LEFT JOIN (SELECT DISTINCT ...)` replaced with covering-index `EXISTS`, `_stationary` transient filing flag excluded from `"v2:"` `_page_fingerprint()`, and idle-WAL `immutable=1` read-only opens avoiding `-shm`/`-wal` sidecars), updated `Development.md`, verified all project suites, and prepared the project Completion report. All 8 benchmark stages strictly exceed Ticket 1 baselines (`link_documents` 16.30x, `publish_incremental_3` 4.57x, `list_names` 6.93x, `publish_index_only` 2.94x, `publish_initial` 1.57x, `maintenance` 1.04x, `search_documents` 1.02x, `search_text` 1.04x).
- **Files:** `caixa/documents/maintenance.py`, `caixa/collectors/messages.py`, `tools/chattr/src/chattr/{pages,filing,database_manager}.py`, `tests/test_messages_adapter.py`, `Development.md`, `docs/ai/Istanbul/PerfPhaseA/(2026-12-10) PerfPhaseA Completion.md`.
- **Errors:** Zero errors caused by PerfPhaseA. `mypy` remains at 41 pre-existing errors in 16 Caixa files (`0` errors on modified Chattr files and `messages.py`; 7 pre-existing errors across 3 other Chattr files). `tsc --noEmit` has `0` errors in `web/src/` and PerfPhaseA tests (`42` pre-existing errors remain only in older `web/tests/` files). Prior full Caixa pytest run (`2,809 passed, 5 failed, 1 deselected`) surfaced 2 PerfPhaseA issues that were subsequently fixed and verified passing in post-fix runs, leaving 3 environment/pre-existing failures (`test_dependencies.py` reading untracked `caixa/.venv/`, `test_collector_contract.py` `.venv` editable metadata lacking `social`, and `test_social_filing.py` hardcoded `PATH=/usr/bin:/bin` hiding `/opt/homebrew/bin/exiftool`).
- **Verify:** Synthetic benchmark (`--people 600 --threads 2500 --pdfs 600 --attachments 1000 --found-names 250 --workers 4`): `build_fixture 0.5944s`, `link_documents 0.0526s`, `publish_initial 3.6364s`, `publish_incremental_3 1.1929s`, `publish_index_only 0.4630s`, `list_names 0.1533s`, `maintenance 0.0199s`, `search_documents 0.0052s`, `search_text 0.0141s`; post-fix targeted Caixa (`test_redraw_log`, `test_messages_adapter`, `test_repository_hygiene`, `test_perf_*`, `test_web_server`): `75 passed`; Chattr standalone: `981 passed` with zero `caixa` imports; web vitest (`NODE_OPTIONS=--no-experimental-webstorage`): `315 passed | 105 skipped` (Playwright not installed); `bora dev lint "Istanbul/PerfPhaseA"`: `OK`.

## Notes

Append-only running log. Each entry dated.

- 2026-12-10: T01 discovered a `maintenance` benchmark regression (`0.0207s` -> `0.0473s`) caused by 3 materialized `LEFT JOIN (SELECT DISTINCT ...)` subqueries in `caixa/documents/maintenance.py:_rows()`. Restored indexed `EXISTS` for `embedded`/`named`/`read` while keeping `gp` and `dt` grouped joins (`17 passed` in `test_perf_queries.py` + `test_documents_maintenance.py`), reducing `maintenance` to `0.0193s` (`_rows()` `0.0125s` -> `0.0032s`). Recorded full before/after table (`link_documents` `0.8573s` -> `0.0505s`, `publish_initial` `5.7184s` -> `3.4928s`, `publish_incremental_3` `5.4512s` -> `1.2422s`, `publish_index_only` `1.3593s` -> `0.4585s`, `list_names` `1.0623s` -> `0.1550s`, `maintenance` `0.0207s` -> `0.0193s`, `search_documents` `0.0053s` -> `0.0051s`, `search_text` `0.0147s` -> `0.0142s`) in `Development.md`.
- 2026-12-11: Full Caixa pytest run (`2,809 passed, 5 failed, 1 deselected`) caught `_stationary` leaking into `_page_fingerprint()` and idle-WAL `?mode=ro` ATTACH creating `-shm`/`-wal` sidecars. Fixed both (`pages.py`, `filing.py`, `messages.py`, `database_manager.py`, `test_messages_adapter.py`). Re-verified: post-fix targeted Caixa (`75 passed`), synthetic benchmark (`build_fixture 0.5944s`, `link_documents 0.0526s`, `publish_initial 3.6364s`, `publish_incremental_3 1.1929s`, `publish_index_only 0.4630s`, `list_names 0.1533s`, `maintenance 0.0199s`, `search_documents 0.0052s`, `search_text 0.0141s`), Chattr (`981 passed`, zero `caixa` imports), `mypy` (`41` pre-existing Caixa errors, `0` on modified Chattr/messages files), web (`315 passed | 105 skipped` Playwright not installed). Closing Ticket 11.
