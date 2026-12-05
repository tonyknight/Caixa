---
id: 20261205-04-the-maintenance-tab
title: "The Maintenance tab"
type: feature
priority: medium
status: todo
created: 2026-12-05
updated: 2026-12-05
closed:
notes: ""
parent:
depends_on: [20261205-01-maintenance-candidates-and-estimates, 20261205-02-time-boxed-jobs, 20261205-03-advisory-reading-and-the-value-report]
subtasks: []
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

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
