---
id: 20261130-01-the-pdfs-on-today-s-index
title: The PDFs on today's index
type: feature
priority: high
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: in-progress
current_task: T02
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

Status: in-progress
Current task: T02

**Design:**

- Today, the index of a box with messages is Chattr's, and carries **Documents ▸ PDF** only after a
  full redraw (`_refresh_all`, which gives Chattr Caixa's `index_links`). A PDF import calls only
  `draw_documents`. A box with no messages gets a small index from `draw_documents`, but only
  once (`if not index.exists()`), so its count never changes.
- `caixa/documents/view.py`:
  - `shown_count(text) -> Optional[int]`: the PDF count an index shows, from Chattr's sidebar link
    or the small index's link; `None` when it shows none.
  - `chattrs_index(box) -> bool`: the box's `index.html` is Chattr's (its body is
    `class="index-page"`).
  - `pdf_count(box) -> int`, which `index_links` uses too.
- `caixa/documents/pages.py`, `draw_documents`: the small index is written whenever the box's
  index is not Chattr's and its text would change, not only when it is missing. It is still
  never recorded in `documents-pages.json`, so a later Chattr index is never removed as stale.
- `caixa/service.py`, after an import job: when the box's index is Chattr's and the PDF count it
  shows differs from the box's, the people-aware collector redraws the index alone
  (`refresh(scope="index")`, which passes `index_links`). An import that changed no count draws
  nothing. Undo already redraws everything.

### T01: The small index stays current

- Files: `caixa/documents/view.py`, `caixa/documents/pages.py`, `tests/test_documents_view.py`.
- RED: in a box with no messages, a second PDF import leaves the small index at its first count;
  `shown_count` does not exist.
- GREEN: the helpers; `draw_documents` rewrites the small index when it is not Chattr's.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_documents_view.py`, then
  `python -m mypy --python-version 3.12 caixa` (8 errors, the baseline).
- [x] done
### T02: A PDF import redraws today's index alone

- Files: `caixa/service.py`, `tests/test_documents_view.py`.
- RED: through the service, a box with WhatsApp messages and then a PDF import has no
  **Documents ▸ PDF** in its index.
- GREEN: after an import job, the index is redrawn alone when its PDF count is out of date. An
  import that adds nothing leaves `index.html` untouched (same bytes and modification time).
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_documents_view.py
  tests/test_pdf_collector.py tests/test_service_jobs.py`, then mypy as above.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
