---
id: 20261205-01-maintenance-candidates-and-estimates
title: Maintenance candidates and estimates
type: feature
priority: medium
status: in-progress
created: 2026-12-05
updated: 2026-12-05
closed:
notes: ''
parent:
depends_on: []
subtasks: []
current_task: T02
plan_status: in-progress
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

Status: in-progress
Current task: T02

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

### T03: `maintenance.documents` and `caixa documents maintenance`
Files: `caixa/service.py`, `caixa/cli.py`, `tests/test_worker_protocol.py`, `tests/test_web_server.py`, `tests/test_documents_maintenance.py`
Verify: `python -m pytest tests/test_documents_maintenance.py tests/test_worker_protocol.py tests/test_web_server.py -q`
- [ ] todo

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
