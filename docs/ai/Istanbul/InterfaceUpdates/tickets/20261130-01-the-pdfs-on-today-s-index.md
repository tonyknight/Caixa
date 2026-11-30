---
id: 20261130-01-the-pdfs-on-today-s-index
title: "The PDFs on today's index"
type: feature
priority: high
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

After a PDF import, the box's index shows nothing new: the index is drawn by Chattr, and the
**Documents ▸ PDF** link is added only when the messages pages are next redrawn. This ticket
redraws today's index alone after a PDF import, and after document changes are drawn, so the
maintainer can work with the PDFs while the shell is built.

## Acceptance criteria

- [ ] After a PDF import, `index.html` links **Documents ▸ PDF** with its count, with no message import or full redraw.
- [ ] After document changes are drawn (**Update the pages** with document corrections waiting), the count is current.
- [ ] A box with no messages imported yet still gets an index that links the PDFs.
- [ ] A PDF import that adds nothing leaves the index as it is.

## Context

Requirements: R1, D5. `caixa/collectors/chattr.py` (`refresh(scope='index')`, `index_links`), `caixa/documents/view.py`, `caixa/collectors/pdfImport.py`.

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
