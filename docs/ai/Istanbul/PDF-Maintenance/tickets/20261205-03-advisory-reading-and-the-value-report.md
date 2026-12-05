---
id: 20261205-03-advisory-reading-and-the-value-report
title: "Advisory reading and the value report"
type: feature
priority: medium
status: todo
created: 2026-12-05
updated: 2026-12-05
closed:
notes: ""
parent:
depends_on: [20261205-02-time-boxed-jobs]
subtasks: []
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

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
