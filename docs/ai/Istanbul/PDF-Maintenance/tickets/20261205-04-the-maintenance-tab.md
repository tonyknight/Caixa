---
id: 20261205-04-the-maintenance-tab
title: The Maintenance tab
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
- 20261205-02-time-boxed-jobs
- 20261205-03-advisory-reading-and-the-value-report
subtasks: []
plan_status: done
---
## Description

The Maintenance tab beside Import: Text and Reading cards (candidates, estimate, filter, Run for N minutes or N documents), Phase 2 readiness with an Embed button, tool status and the value report; and on the PDF page the selection bar's Read text and Read with model. Requirements R7, D4.

## Acceptance criteria

- [ ] A Maintenance entry in the window's navigation, with English and Chinese strings (key parity test passes)
- [ ] Text and Reading cards show counts, pages, an estimate and a filter; Run for N minutes / N documents starts the job and shows progress and remaining
- [ ] Readiness shows text, summary and embedding coverage and can start `documents.embed`; tool status and the value report are shown
- [ ] A read-only box shows the page without run buttons
- [ ] The PDF page's selection bar has Read text and Read with model for the chosen rows (served, not read-only)
- [ ] `web/` rebuilt (`npm run build`) and the bundle committed

## Context

Requirements R7, D4; `web/src/client/CaixaPage.tsx`, `pages/SettingsPage.tsx`, `api.ts`, `locales.ts`, `documents-index.js` (selection bar).

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: a **Maintenance** tab (after Import in the navigation) draws what `maintenance.documents` and `maintenance.value` return: a Text card and a Reading card (candidates, pages, an estimated time, a filter of years, identity and tag, "Run for N minutes" and "N documents"), Phase 2 readiness with an Embed button, tool status (`maintenance.tools`: OCR tools with their versions or what is missing, and whether a local model can be used), and the value report. A run starts `documents.reprocess` or `documents.enrich` (advisory for the organized, or the ordinary reading of the others) with the limits and filter, and takes you to the job; read-only boxes see the numbers and no buttons. On the PDF page the selection bar gains **Read text** and **Read with model** for the rows chosen. English and Chinese strings; the bundle is rebuilt.

### T01: `maintenance.tools`, the service method and its command line
Files: `caixa/documents/maintenance.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_worker_protocol.py`, `tests/test_documents_maintenance.py`
Verify: `python -m pytest tests/test_documents_maintenance.py tests/test_worker_protocol.py tests/test_web_server.py -q`
- [ ] todo
- [x] done
### T02: the API, the page and the navigation
Files: `web/src/client/api.ts`, `web/src/client/pages/MaintenancePage.tsx` (new), `CaixaPage.tsx`, `locales.ts`, `caixa.module.css`, `web/tests/fake-api.ts`, `web/tests/maintenance-page.test.tsx` (new)
Verify: `cd web && npx vitest run tests/maintenance-page.test.tsx tests/page.test.tsx`
- [ ] todo
- [x] done
### T03: Read text and Read with model on the PDF page
Files: `caixa/documents/templates/documents.html`, `caixa/documents/templates/documents-index.js`, `web/tests/e2e-documents-rows.test.ts`
Verify: `cd web && npx vitest run tests/e2e-documents-rows.test.ts`
- [ ] todo
- [x] done
### T04: the tab in a real browser, and the bundle
Files: `web/tests/e2e-maintenance.test.ts` (new), `caixa/data/web/*`
Verify: `cd web && npm run build && npx vitest run tests/e2e-maintenance.test.ts`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** A **Maintenance** tab after Import. It shows the Text and Reading queues from `maintenance.documents` (counts, pages, an estimate, the first candidates), a filter of years, identity and tag that narrows both and the runs, Phase 2 readiness with an Embed button, the tools (`maintenance.tools`: OCRmyPDF and Tesseract with versions, or what is missing; whether a model can be used) and the value report; a run starts `documents.reprocess` or `documents.enrich` (advisory for the organized, in full for the others) with `max_minutes`, `max_documents` and the filter, and goes to the job; a read-only box sees the numbers and no buttons. The PDF page's selection bar has **Read text** and **Read with model** for the rows chosen. `caixa documents maintenance --tools` says the tools in words. English and Chinese strings (key parity holds); the bundle was rebuilt. The `totals` of a queue also count the organized candidates.
- **Files:** `web/src/client/pages/MaintenancePage.tsx` (new), `CaixaPage.tsx`, `locales.ts`, `caixa/documents/maintenance.py` (`tools`, `totals.organized`), `caixa/service.py`, `caixa/cli.py`, `caixa/documents/templates/documents.html`, `documents-index.js`, `caixa/data/web/*`, `docs/Documentation/Collector.md`, `tests/test_documents_maintenance.py`, `tests/test_documents_rows.py`, `tests/test_worker_protocol.py`, `web/tests/maintenance-page.test.tsx` (new), `web/tests/e2e-maintenance.test.ts` (new), `web/tests/e2e-documents-rows.test.ts`, `web/tests/page.test.tsx` (the navigation list, as agreed by D4)
- **Errors:** none unexpected; the window reaches the new methods through `api.call`, so no wrapper was added to `Api`.
- **Verify:** `python -m pytest tests/test_documents_maintenance.py tests/test_worker_protocol.py tests/test_web_server.py tests/test_documents_rows.py -q`, `cd web && npx vitest run tests/maintenance-page.test.tsx tests/page.test.tsx tests/e2e-maintenance.test.ts tests/e2e-documents-rows.test.ts`, `npm run build`; the whole suites before the ticket was closed

## Notes

Append-only running log. Each entry dated.
