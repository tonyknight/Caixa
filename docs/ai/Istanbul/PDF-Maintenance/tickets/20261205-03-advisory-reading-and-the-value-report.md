---
id: 20261205-03-advisory-reading-and-the-value-report
title: Advisory reading and the value report
type: feature
priority: medium
status: done
created: 2026-12-05
updated: 2026-12-05
closed: 2026-12-05
notes: ''
parent:
depends_on:
- 20261205-02-time-boxed-jobs
subtasks: []
plan_status: done
---
## Description

Advisory reading of organized (`named_only`) documents, a value report, and the summary shown. The model records a summary, type, category, people and organizations, and its own date and author beside the name's; it never changes the name's date, author, identity, tags or filing. `maintenance.value` reports how often it agrees with the names. The overlay and the row tooltip show the summary, marked as a model's. Requirements R3, R4, R6, D3.

## Acceptance criteria

- [ ] An advisory run over `named_only` documents leaves title, date, author, file path, tags, people links and review exactly as before (a snapshot test)
- [ ] It records `ai_inference` fields (summary, type, category, person, organization, model_date, model_author) and the summary on the document, and sets `ai_status` completed
- [ ] It never runs in an import or in an unnamed `documents enrich`; only when asked for (`--advisory`, the tab)
- [ ] `maintenance.value` returns counts, the share of date and author agreement and the disagreements, without page text
- [ ] The overlay shows "Summary by <model>"; the row tooltip a short form

## Context

Requirements R3, R4, R6, D3; `caixa/documents/enrich.py` (`_save_reading`, `_summary_and_tags`, `_chosen`), `caixa/documents/reconcile.py`, `document.js`, `rows.html`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: reading a `named_only` document is always advisory, however it is asked for (by id, `--all`, or `advisory`): the model's answer is recorded as the model's and nothing of the name moves. `enrich_documents(advisory=True)` chooses the organized documents with no `enrich` run; without it, organized documents are left alone (as an unnamed `documents enrich` does today). In `_save_reading` an advisory document records its summary, type and category (the columns, not the name), its people and organizations as `model_person` and `model_organization`, and the model's date and author as `model_date` and `model_author` beside the name's; it writes no tags, no title, no `author`/`date` field, runs no reconciliation and moves nothing; `ai_status` becomes completed and the run's report says `advisory: true`. `maintenance.value` compares `model_date` and `model_author` with the name's. The row carries the summary (`data-summary`, `data-summary-by`), the overlay shows "Summary by <model>" and the title link carries a short tooltip. Also: a reading that cannot start (no model, none chosen) reports `done`, `remaining` and `stopped_by` like the others.

### T01: advisory selection, and the early returns of `enrich_documents`
Files: `caixa/documents/enrich.py`, `web/src/client/pages/JobsPage.tsx`, `web/src/client/locales.ts`, `tests/test_documents_advisory.py` (new)
Verify: `python -m pytest tests/test_documents_advisory.py tests/test_documents_limits.py -q -k "select or early or plain or advisory_reads or unavailable"`
- [ ] todo
- [x] done
### T02: advisory recording
Files: `caixa/documents/enrich.py`, `tests/test_documents_advisory.py`
Verify: `python -m pytest tests/test_documents_advisory.py tests/test_documents_enrich.py tests/test_organized_import.py -q`
- [ ] todo
- [x] done
### T03: `maintenance.value`, the service option and the commands
Files: `caixa/documents/maintenance.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_worker_protocol.py`, `tests/test_documents_advisory.py`
Verify: `python -m pytest tests/test_documents_advisory.py tests/test_worker_protocol.py tests/test_web_server.py -q`
- [ ] todo
- [x] done
### T04: the summary shown in the overlay and as a tooltip
Files: `caixa/documents/view.py`, `caixa/documents/templates/rows.html`, `caixa/documents/templates/document.js`, `tests/test_documents_rows.py`, `web/tests/e2e-documents-rows.test.ts`
Verify: `python -m pytest tests/test_documents_rows.py tests/test_documents_view.py -q && cd web && npx vitest run tests/e2e-documents-rows.test.ts`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** Reading an organized (`named_only`) document with the model is now always advisory, however it is asked for (an id, `--all`, or `advisory`): the answer is recorded as the model's and the name is left exactly as it was. `enrich_documents(advisory=True)` chooses the organized documents not yet read; an unnamed `documents enrich` leaves them alone. An advisory reading records the summary, the type and the category (on the document), the people and organizations named (`model_person`, `model_organization`), and the model's date and author beside the name's (`model_date`, `model_author`); it writes no tag, no title and no `author` or `date` field, runs no reconciliation, moves nothing, and marks the run `advisory`. `maintenance.value` (service method and `caixa documents maintenance --value`) reports how often the model's date (the same, or a coarser or finer form) and author (the same name, or one containing the other as words) agree with the names, and lists the disagreements without page text. `caixa documents enrich --advisory` and the service option `advisory` start it. A reading that cannot start, or has nothing to read, now reports `done`, `remaining` and `stopped_by` too (the Jobs page says "not run: no model could be used"). The row carries the summary (`data-summary`, `data-summary-by`, and the title link's tooltip), and the document overlay shows "Summary by <model>: …".
- **Files:** `caixa/documents/enrich.py`, `caixa/documents/maintenance.py` (`value`), `caixa/service.py`, `caixa/cli.py`, `caixa/documents/view.py`, `caixa/documents/templates/rows.html`, `document.js`, `document.css`, `web/src/client/pages/JobsPage.tsx`, `locales.ts`, `caixa/data/web/*`, `tests/test_documents_advisory.py` (new), `tests/test_worker_protocol.py`, `web/tests/jobs-page.test.tsx`, `web/tests/e2e-documents-rows.test.ts`
- **Errors:** none unexpected; the stand-in model offers a tag on purpose, and a test shows it is never kept.
- **Verify:** `python -m pytest tests/test_documents_advisory.py tests/test_documents_enrich.py tests/test_organized_import.py tests/test_documents_limits.py -q` (99 passed), `tests/test_worker_protocol.py tests/test_web_server.py`, `tests/test_documents_rows.py tests/test_documents_view.py tests/test_documents_pages.py`, `cd web && npx vitest run tests/jobs-page.test.tsx tests/page.test.tsx tests/e2e-documents-rows.test.ts`, `npm run build`; the whole suites before the ticket was closed

## Notes

Append-only running log. Each entry dated.
