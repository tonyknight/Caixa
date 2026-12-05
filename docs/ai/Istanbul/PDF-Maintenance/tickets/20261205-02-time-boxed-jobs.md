---
id: 20261205-02-time-boxed-jobs
title: "Time-boxed jobs"
type: feature
priority: medium
status: todo
created: 2026-12-05
updated: 2026-12-05
closed:
notes: ""
parent:
depends_on: [20261205-01-maintenance-candidates-and-estimates]
subtasks: []
---

## Description

Make the two existing jobs time-boxed and resumable: `documents.reprocess` (OCR) and `documents.enrich` (model) take `max_minutes`, `max_documents` and a `filter`; a limit is checked between documents; the result says `done`, `remaining` and `stopped_by`. Requirement R2.

## Acceptance criteria

- [ ] `max_documents` stops after that many documents; `remaining` counts the rest
- [ ] `max_minutes` stops after the document in progress when the time has passed (tested with a fake clock); nothing is half-written
- [ ] An unfinished run leaves the rest with their status so the next run takes them; a document left `processing` is read again
- [ ] `filter` (item ids, resolved by the maintenance model) narrows a run; cancel still works
- [ ] Both CLI commands accept the limits; the Jobs page shows done and remaining

## Context

Requirements R2; `caixa/documents/reprocess.py`, `caixa/documents/enrich.py::enrich_documents`, `Service._enqueue`, `caixa/parallel.in_parallel` (its `stop` callback).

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
