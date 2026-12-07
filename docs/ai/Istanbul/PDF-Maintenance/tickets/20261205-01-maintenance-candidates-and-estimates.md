---
id: 20261205-01-maintenance-candidates-and-estimates
title: Maintenance candidates and estimates
type: feature
priority: medium
status: done
created: 2026-12-05
updated: 2026-12-05
closed: 2026-12-05
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

The first piece of the Maintenance tab's brain: for the documents in a box, say what OCR and a local model could still add. `caixa/documents/maintenance.py` returns candidates for **Text** and **Reading** with pages, characters and an estimated time, a filter, and Phase 2 readiness; the service method `maintenance.documents` and the command `caixa documents maintenance` read it. Read-only (works in a read-only box). Requirements R1, R5, R14.

## Acceptance criteria

- [ ] `maintenance.documents(queue, filter)` lists Text candidates (`ocr_status` needs_ocr, failed, partial, or `validation_status` unchanged_copy) and Reading candidates (organized documents not yet read; others unread, failed or needing a look), each with item id, title, identity, year, pages, characters and why
- [ ] Totals and an estimated duration: median seconds per page of earlier `ocr` runs and per document of earlier `enrich` runs; defaults (6 s/page, 25 s/document) before any
- [ ] Filters: year range, identity or category, tag, item ids
- [ ] Readiness: documents with text, with a summary, with embeddings, out of all
- [ ] `caixa documents maintenance [--queue text|reading] [--filter …] [--json]`; works with `--read-only`
- [ ] The method name is in `tests/test_worker_protocol.py` and passes the web server's name guard

## Context

Requirements R1, R5, R14; `caixa/documents/reprocess.py::_candidates`, `caixa/documents/enrich.py::_chosen`, `records.list_documents`, `document_runs`, `document_pages.class`, `chunks`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: `caixa/documents/maintenance.py` reads the master (read-only) and answers three questions: `candidates(box, queue, filter)` for `text` and `reading`, `readiness(box)`, and `estimate` (median seconds per page of earlier `ocr` runs and per document of earlier `enrich` runs, from a `seconds` the two runs now record; 6 s/page and 25 s/document before any). A Text candidate is a document with `ocr_status` in needs_ocr/failed/partial or `validation_status` unchanged_copy, its pages being those classed needs_ocr, broken_text or poor. A Reading candidate is a `named_only` document with no `enrich` run (the advisory kind), or an ordinary one with `ai_status` pending, processing, failed or needs_review. The filter is a year range, an identity name or a category key, a tag, or item ids. The service method `maintenance.documents` and `caixa documents maintenance` only read.

### T01: record how long OCR and reading took
Files: `caixa/documents/importing.py`, `caixa/documents/reprocess.py`, `caixa/documents/enrich.py`, `tests/test_documents_maintenance.py` (new)
Verify: `python -m pytest tests/test_documents_maintenance.py -q -k took`
- [ ] todo
- [x] done
### T02: `maintenance.candidates`, `estimate` and `readiness`
Files: `caixa/documents/maintenance.py` (new), `tests/test_documents_maintenance.py`
Verify: `python -m pytest tests/test_documents_maintenance.py -q`
- [ ] todo
- [x] done
### T03: `maintenance.documents` and `caixa documents maintenance`
Files: `caixa/service.py`, `caixa/cli.py`, `tests/test_worker_protocol.py`, `tests/test_web_server.py`, `tests/test_documents_maintenance.py`
Verify: `python -m pytest tests/test_documents_maintenance.py tests/test_worker_protocol.py tests/test_web_server.py -q`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `caixa/documents/maintenance.py` answers what OCR and a model could still add: `candidates(box, queue, filter)` for `text` (OCR never run, failed, partial or left as the unchanged copy; pages classed needs_ocr, broken_text or poor) and `reading` (organized documents not yet read advisorily; others pending, processing, failed or needing another reading; locked and probable duplicates left out), with pages, characters, why and an estimated duration; `readiness(box)` (documents with text, a summary, embeddings). Estimates rest on the seconds earlier OCR (`ocr`, `reprocess`) and reading (`enrich`) runs now record, the median per page and per document, and on defaults (6 s/page, 25 s/document) before any. The service method `maintenance.documents` (both queues, or one, under a filter of years, identity, category, tag or item ids; read-only safe) and `caixa documents maintenance [--queue] [--year FROM TO] [--identity] [--category] [--tag] [--json]`.
- **Files:** `caixa/documents/maintenance.py` (new), `caixa/documents/importing.py` (`ocr_effort`), `caixa/documents/reprocess.py`, `caixa/documents/enrich.py` (`seconds` on the run), `caixa/service.py`, `caixa/cli.py`, `tests/test_documents_maintenance.py` (new), `tests/test_worker_protocol.py`
- **Errors:** none unexpected. The first full run of the suite spanned edits to ticket 02's code, so it was run again on the final code.
- **Verify:** `python -m pytest tests/test_documents_maintenance.py tests/test_worker_protocol.py tests/test_web_server.py -q` (61 passed); the OCR, reading, privacy and collector files (98 passed); the whole suite, see ticket 02's report

## Notes

Append-only running log. Each entry dated.
