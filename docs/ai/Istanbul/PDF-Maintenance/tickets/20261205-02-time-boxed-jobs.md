---
id: 20261205-02-time-boxed-jobs
title: Time-boxed jobs
type: feature
priority: medium
status: done
created: 2026-12-05
updated: 2026-12-05
closed: 2026-12-05
notes: ''
parent:
depends_on:
- 20261205-01-maintenance-candidates-and-estimates
subtasks: []
plan_status: done
---
## Description

Make the two existing jobs time-boxed and resumable: `documents.reprocess` (OCR) and `documents.enrich` (model) take `max_minutes`, `max_documents` and a `filter`; a limit is checked between documents; the result says `done`, `remaining` and `stopped_by`. Requirement R2.

## Acceptance criteria

- [ ] `max_documents` stops after that many documents; `remaining` counts the rest
- [ ] `max_minutes` stops after the document in progress when the time has passed (tested with a fake clock); nothing is half-written
- [ ] An unfinished run leaves the rest with their status so the next run takes them; a document left `processing` is read again
- [ ] `filter` (item ids, resolved by the maintenance model) narrows a run; cancel still works
- [ ] Both CLI commands accept the limits; the Jobs page shows done and remaining

## Context

Requirements R2; `caixa/documents/reprocess.py`, `caixa/documents/enrich.py::enrich_documents`, `Service._enqueue`, `caixa/parallel.in_parallel` (its `stop` callback).

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: a small `Limits` (`caixa/documents/limits.py`) holds `max_minutes`, `max_documents` and a clock (a fake one in tests). `draw(items)` wraps a job's lazily drawn items and counts those started; `reached()` says `documents` when that many have started, `minutes` when the time has passed, else nothing. It is the `stop` callback of `parallel.in_parallel`, which asks it before each new item, so a limit never cuts a document short and the ones already running are saved. `reprocess` and `enrich_documents` take `limits`, and their results gain `done` (this run), `remaining` (chosen and never started) and `stopped_by` (`minutes`, `documents` or `finished`). What is left keeps its status, so the next run takes it. The service builds `Limits` from the job options `max_minutes` and `max_documents`, and resolves a `filter` (years, identity, category, tag) to item ids through `maintenance.candidates`; for reading, organized documents are left out of a filter until the advisory reading exists (ticket 03). The two commands take `--max-minutes`, `--max-documents` and the filter flags; the Jobs page shows done and remaining.

### T01: `Limits`
Files: `caixa/documents/limits.py` (new), `tests/test_documents_limits.py` (new)
Verify: `python -m pytest tests/test_documents_limits.py -q`
- [ ] todo
- [x] done
### T02: limits in `reprocess` and `enrich_documents`
Files: `caixa/documents/reprocess.py`, `caixa/documents/enrich.py`, `tests/test_documents_limits.py`
Verify: `python -m pytest tests/test_documents_limits.py tests/test_pdf_reprocess.py tests/test_documents_enrich.py -q`
- [ ] todo
- [x] done
### T03: the job options, the filter, the commands and the Jobs page
Files: `caixa/service.py`, `caixa/cli.py`, `web/src/client/pages/JobsPage.tsx`, `web/src/client/locales.ts`, `tests/test_documents_limits.py`, `web/tests/jobs-page.test.tsx`
Verify: `python -m pytest tests/test_documents_limits.py tests/test_worker_protocol.py tests/test_web_server.py -q && cd web && npx vitest run tests/jobs-page.test.tsx`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `caixa/documents/limits.py` (`Limits`: `max_minutes`, `max_documents`, a clock; `draw` counts started documents, `reached` says `documents` or `minutes`, `outcome` gives `done`, `remaining`, `stopped_by`). It is the `stop` of `parallel.in_parallel`, which asks before each new document, so a limit never cuts a document short. `reprocess` and `enrich_documents` take `limits` and report `done`, `remaining` and `stopped_by` (`enrich` also `failures` when the model failed several times in a row); what is left keeps its status for the next run. The service takes `max_minutes`, `max_documents` and a `filter` (`year_from`, `year_to`, `identity`, `category`, `tag`) on `documents.reprocess` and `documents.enrich`, resolving the filter to the item ids of the maintenance queue at run time (organized documents are left out of a reading filter until ticket 03); a filter that names nothing reads nothing. The two commands take `--max-minutes`, `--max-documents`, `--year`, `--identity`, `--category`, `--tag` and say what a limit left; the Jobs page shows "N done, M left for the next run (why)". The bundle was rebuilt.
- **Files:** `caixa/documents/limits.py` (new), `caixa/documents/reprocess.py`, `caixa/documents/enrich.py`, `caixa/service.py`, `caixa/cli.py`, `web/src/client/pages/JobsPage.tsx`, `web/src/client/locales.ts`, `caixa/data/web/*`, `tests/test_documents_limits.py` (new), `web/tests/jobs-page.test.tsx`
- **Errors:** the locale test refuses a key it cannot find used literally, so the page maps the stop reasons through a table of literal keys; `-q` output of a first CLI test failed on wording of my own test only.
- **Verify:** `python -m pytest tests/test_documents_limits.py tests/test_pdf_reprocess.py tests/test_documents_enrich.py -q` (73 passed), `tests/test_worker_protocol.py tests/test_web_server.py`, `cd web && npx vitest run tests/jobs-page.test.tsx tests/page.test.tsx` (35 passed), `npm run build`; the whole Python suite and the web suite before the ticket was closed

## Notes

Append-only running log. Each entry dated.
