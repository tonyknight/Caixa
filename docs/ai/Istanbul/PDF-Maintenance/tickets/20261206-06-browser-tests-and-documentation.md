---
id: 20261206-06-browser-tests-and-documentation
title: Browser tests and documentation
type: feature
priority: medium
status: done
created: 2026-12-06
updated: 2026-12-06
closed: 2026-12-06
notes: ''
parent:
depends_on:
- 20261206-05-the-new-tab
subtasks: []
plan_status: done
---
## Description

Playwright tests of both loops, and the documentation and Completion report for this redesign.

## Acceptance criteria

- [ ] Playwright: look, review, rename and import, what is left, look again
- [ ] Playwright: pick identities, OCR, the list updates; summary trial, keep
- [ ] `Collector.md`, the README and the Completion report are updated

## Context

Requirements R16-R24 and D5-D9 (amended 2026-12-06); the plan approved 2026-12-06; the tickets 20261205-01 to 09 it builds on.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: the browser tests of both loops had to be rewritten when the old cards went (they would have failed), so they were made with ticket 20261206-05 and are counted here: `web/tests/e2e-library.test.ts` (look, groups, a ticked sure one, Open, a name finished by hand, rename and import in one step, what is left, name the last by hand and look again, never leaving the tab; read-only shows the review and nothing to change) and `web/tests/e2e-maintenance.test.ts` (who needs OCR by identity, a run for the identities ticked that recounts, a summary trial that saves nothing until kept and then adds only the summary, search by meaning's card, read-only). What remains is the documentation (`Collector.md`, the README), the acceptance boxes for R16-R24 in the Requirements, the whole-project verification and the Completion document.

### T01: the browser tests of both loops
Files: `web/tests/e2e-library.test.ts`, `web/tests/e2e-maintenance.test.ts`
Verify: `cd web && npx vitest run tests/e2e-library.test.ts tests/e2e-maintenance.test.ts`
- [ ] todo
- [x] done
### T02: documentation
Files: `docs/Documentation/Collector.md`, `README.md`
Verify: `bora dev lint "Istanbul/PDF-Maintenance"`
- [ ] todo
- [x] done
### T03: acceptance, verification and the Completion document
Files: the Requirements file, the tickets, `docs/ai/Istanbul/PDF-Maintenance/(2026-12-05) PDF-Maintenance Completion.md`
Verify: `python -m pytest -q`, `cd web && npx vitest run`, `bora dev report build "Istanbul/PDF-Maintenance" --force`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** Browser tests of both loops (made with ticket 05, because the old ones would have failed): the leftover loop (look without leaving the tab, groups, a sure one ticked with the page's day as evidence, Open and the file route's 404, a name finished by hand, rename and import in one step, what is left, name the last by hand and look again, read-only) and the improve loop (who needs OCR by identity, a run for the identities ticked that recounts, a summary trial that saves nothing until kept and then adds only the summary, search by meaning's card, read-only). `Collector.md` and the README describe the two jobs, and the Requirements acceptance boxes R16-R24 are ticked, each backed by a named test.
- **Files:** `web/tests/e2e-library.test.ts`, `e2e-maintenance.test.ts`, `docs/Documentation/Collector.md`, `README.md`, the Requirements file
- **Errors:** none beyond those of ticket 05; the PDF page's selection bar still has *Read text* and *Read with model* from the earlier project: the second can read, rename and refile a document that is not organized, so it is the one place a model can still change a document from the window, which D5 says the Maintenance tab never does; left for the maintainer to decide whether it should become a summary trial there
- **Verify:** `python -m pytest -q` (2621 passed) and `cd web && npx vitest run` (383 passed); `bora dev lint` and `bora dev report build --force`

## Notes

Append-only running log. Each entry dated.
