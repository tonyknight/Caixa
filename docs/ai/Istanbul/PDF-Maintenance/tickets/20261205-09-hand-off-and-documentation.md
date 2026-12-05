---
id: 20261205-09-hand-off-and-documentation
title: "Hand-off and documentation"
type: feature
priority: medium
status: todo
created: 2026-12-05
updated: 2026-12-05
closed:
notes: ""
parent:
depends_on: [20261205-04-the-maintenance-tab, 20261205-08-review-and-rename-in-place]
subtasks: []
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

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
