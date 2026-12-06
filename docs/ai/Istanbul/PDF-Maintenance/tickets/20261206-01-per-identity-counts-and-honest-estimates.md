---
id: 20261206-01-per-identity-counts-and-honest-estimates
title: "Per-identity counts and honest estimates"
type: feature
priority: medium
status: todo
created: 2026-12-06
updated: 2026-12-06
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

`maintenance.groups(task)` lists, per identity, the documents and pages needing OCR, a summary, or embeddings, with the time divided by the Workers setting; `documents.reprocess` and `documents.embed` can be limited to chosen identities or documents. Requirements R17, R18, D7.

## Acceptance criteria

- [ ] `maintenance.groups` gives one row per identity (documents, pages, seconds) for `text`, `summary` and `embed`, with totals and the workers
- [ ] Estimates are the measured speed divided by the Workers setting
- [ ] `documents.reprocess` and `documents.embed` run only the identities or item ids given
- [ ] `maintenance.groups` and any new commands are in the protocol list and have a `caixa` command

## Context

Requirements R16-R24 and D5-D9 (amended 2026-12-06); the plan approved 2026-12-06; the tickets 20261205-01 to 09 it builds on.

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
