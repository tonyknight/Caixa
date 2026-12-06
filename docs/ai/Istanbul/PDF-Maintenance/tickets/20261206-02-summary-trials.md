---
id: 20261206-02-summary-trials
title: "Summary trials"
type: feature
priority: medium
status: todo
created: 2026-12-06
updated: 2026-12-06
closed:
notes: ""
parent:
depends_on: [20261206-01-per-identity-counts-and-honest-estimates]
subtasks: []
---

## Description

Summaries are a trial first: `documents.summaries.try` reads at most 100 chosen documents with the model chosen for the run and keeps the results in a private trial store; `documents.summaries.keep` saves only the summary of the rows kept; advisory reading stops writing type and category. Requirements R19, R20, D5, D6.

## Acceptance criteria

- [ ] A trial writes nothing to the master and stores no page text
- [ ] `keep` changes only `summary` and `summary_model` (a snapshot of every other field, tag, link and path is unchanged), without asking the model again
- [ ] The provider (Apple Intelligence or the local endpoint) is chosen per trial, and a second trial can cover the same documents
- [ ] Each trial reports how often the model's date and author agree with the name
- [ ] Uses the Workers setting; time-boxed and cancellable; commands and protocol list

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
