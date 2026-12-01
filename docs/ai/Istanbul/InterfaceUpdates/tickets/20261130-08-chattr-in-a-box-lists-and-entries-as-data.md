---
id: 20261130-08-chattr-in-a-box-lists-and-entries-as-data
title: "Chattr in a box: lists and entries as data"
type: feature
priority: medium
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on:
- 20261130-06-the-section-contract-and-the-shell-s-drawing
subtasks: []
---

## Description

Chattr in a box hands Caixa its lists and entries as data, and does not draw the index, person or
group pages. On its own, it draws them as today.

## Acceptance criteria

- [ ] With Caixa's option, Chattr writes each person's and group's counts by source, span and handles, and each mail conversation's account, labels, date, subject, person and count, as data.
- [ ] With the option, each person's and group's entries are written per year as `{t, source, html}`, rendered by Chattr's own templates.
- [ ] With the option, no `index.html`, person page or group page is written; conversation and mail pages are unchanged.
- [ ] Without the option, Chattr behaves as today, and its tests pass.

## Context

Requirements: R13, D4. `tools/chattr/src/chattr/pages.py`, `commands.py`; `caixa/collectors/chattr.py`.

## Subtasks

See the implementation plan.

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
