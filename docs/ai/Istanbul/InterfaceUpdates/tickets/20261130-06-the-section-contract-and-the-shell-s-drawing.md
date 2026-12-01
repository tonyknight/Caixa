---
id: 20261130-06-the-section-contract-and-the-shell-s-drawing
title: "The section contract and the shell's drawing"
type: feature
priority: medium
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on:
- 20261130-01-the-pdfs-on-today-s-index
subtasks: []
---

## Description

The shell's foundation: the section contract and its registry, drawing with fingerprints, the
record of every file for reset and undo, and `shell.js` among the box's page scripts.

## Acceptance criteria

- [ ] A section declares its key, label, group, order, count, dashboard card, page, data, roles and served tools; the built-in sections are registered.
- [ ] A stand-in section registered in a test appears in the sidebar, on the dashboard and on its own page.
- [ ] Drawing writes only files whose content changed and records them in `.caixa/shell-pages.json`; reset and undo find them.
- [ ] `shell.js` is one of the page scripts whose hash the served policy lists.

## Context

Requirements: R2, R14, D1, D4. New `caixa/shell/`; `caixa/web.py` (`PAGE_SCRIPTS`), `caixa/reset.py`, `caixa/undo.py`.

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
