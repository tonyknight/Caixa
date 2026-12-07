---
id: 20261205-09-hand-off-and-documentation
title: Hand-off and documentation
type: feature
priority: medium
status: done
created: 2026-12-05
updated: 2026-12-05
closed: 2026-12-05
notes: ''
parent:
depends_on:
- 20261205-04-the-maintenance-tab
- 20261205-08-review-and-rename-in-place
subtasks: []
plan_status: done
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

Status: done
Current task: 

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
- [x] done
## Completion report

- **Outcome:** `library.import(folder, confirm)` queues the ordinary organized PDF import for a scanned folder: it refuses without `confirm` (each original is deleted once filed and the import cannot be undone), when the folder was never scanned and when nothing in it is ready. When such a job ends the service scans the folder again, so the sidecar and the job's result (`library: {ready, leftover}`) say what is left. The Library card has **Import the ready ones (N)** behind a confirmation that says the originals are deleted, the box's tags are cleared first and it cannot be undone; the Jobs page says what is left. `caixa library import` asks first (`--yes` to skip). A test guards R14: every `library.*` method has a `caixa library` command, so a method added without one fails. The whole loop (scan, propose, accept, rename, import, what is left) is tested in Python with the real service and in a browser with `caixa serve`. `Collector.md` describes the workbench from scan to import, the README says what the Maintenance tab and `caixa library` do, and the Requirements acceptance boxes R1-R14 are ticked, each backed by a named test.
- **Files:** `caixa/service.py`, `caixa/cli.py`, `tests/test_library_import.py` (new), `tests/test_worker_protocol.py`, `web/src/client/pages/LibraryCard.tsx`, `JobsPage.tsx`, `locales.ts`, `web/tests/library-card.test.tsx`, `jobs-page.test.tsx`, `e2e-library.test.ts`, `caixa/data/web`, `docs/Documentation/Collector.md`, `README.md`, the Requirements file
- **Errors:** my first command test expected the unrenamed insurance file to be ready after the import; it never was (its name is not a strict one), so the test was corrected, not the rule. `Box.create` takes no owner (the owner is a person of the master), so the test fixture adds one.
- **Verify:** `python -m pytest tests/test_library_import.py tests/test_worker_protocol.py -q`; `cd web && npx vitest run tests/library-card.test.tsx tests/jobs-page.test.tsx tests/e2e-library.test.ts`; the whole suites before the ticket was closed.

## Notes

Append-only running log. Each entry dated.

### 2026-12-05
Requirements acceptance boxes R1-R14 ticked, each backed by a named test (see the tickets' completion reports); the maintainer's trial on a copy of the real library is still to do.

### 2026-12-05
Full Python suite (2576 passed) and web suite (367 passed) green at close.
