---
id: 20261205-09-hand-off-and-documentation
title: Hand-off and documentation
type: feature
priority: medium
status: in-progress
created: 2026-12-05
updated: 2026-12-05
closed:
notes: ''
parent:
depends_on:
- 20261205-04-the-maintenance-tab
- 20261205-08-review-and-rename-in-place
subtasks: []
current_task: T03
plan_status: in-progress
---
## Description

Hand-off and documentation: **Import the ready ones** starts the organized import for the scanned folder and shows what is left; every method has a command; the protocol list, `Collector.md`, README, `Development.md`, Requirements and the Completion report are written. Requirements R13, R14, R15.

## Acceptance criteria

- [ ] `library.import` starts the organized import for the folder; the panel shows the result and what remains
- [ ] Every `library.*` and `maintenance.*` method has a `caixa` command and is in `tests/test_worker_protocol.py`
- [ ] End to end with the synthetic family: scan, analyze, accept, rename, import, what is left
- [ ] Documentation updated; nothing logs page text; the Completion report is assembled (`bora dev report`)

## Context

Requirements R13 to R15; `InterfaceUpdates` D30a (`organized_only`); `bora dev report`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: in-progress
Current task: T03

Design: `library.import(folder, confirm)` hands the renamed ready files to the organized import: it queues the ordinary `import` job (collector `pdf`, `organized_only: true`) for a scanned folder, and refuses unless `confirm` is true, because each original is deleted once filed and that import cannot be undone (D30a), and refuses when no file of the folder is ready. When such a job ends, the service scans the same folder again, so the sidecar says what is left (the originals are gone; the leftovers stay), and the job's result carries `library: {ready, leftover}`. The Library card gets **Import the ready ones (N)** behind a confirmation that says plainly that the originals are deleted and it cannot be undone, and shows the result and what remains. A test guards R14: every `library.*` method has a `caixa library` command, so a method added without one fails. Documentation: `Collector.md` (the whole workbench loop), the README's PDF section, `Development.md`, the Requirements acceptance boxes, and the Completion report assembled with `bora dev report`.

### T01: library.import and the rescan
Files: `caixa/service.py`, `caixa/cli.py`, `tests/test_library_import.py` (new), `tests/test_worker_protocol.py`
Verify: `python -m pytest tests/test_library_import.py tests/test_worker_protocol.py -q`
- [ ] todo
- [x] done
### T02: the card's import button and the end-to-end loop
Files: `web/src/client/pages/LibraryCard.tsx`, `web/src/client/locales.ts`, `web/src/client/pages/JobsPage.tsx`, `web/tests/library-card.test.tsx`, `web/tests/e2e-library.test.ts`, `caixa/data/web`
Verify: `cd web && npx vitest run tests/library-card.test.tsx tests/jobs-page.test.tsx tests/e2e-library.test.ts`
- [ ] todo
- [x] done
### T03: documentation, R14 guard and the report
Files: `tests/test_library_import.py`, `docs/Documentation/Collector.md`, `README.md`, `docs/Documentation/Development.md`, the Requirements file, this ticket
Verify: `python -m pytest tests/test_library_import.py -q` and `bora dev lint "Istanbul/PDF-Maintenance"`
- [ ] todo

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
