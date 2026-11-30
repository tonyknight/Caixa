---
id: 20261130-01-the-pdfs-on-today-s-index
title: The PDFs on today's index
type: feature
priority: high
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: Today's index shows the PDFs straight after an import, in boxes with and without
  messages
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

After a PDF import, the box's index shows nothing new: the index is drawn by Chattr, and the
**Documents ▸ PDF** link is added only when the messages pages are next redrawn. This ticket
redraws today's index alone after a PDF import, and after document changes are drawn, so the
maintainer can work with the PDFs while the shell is built.

## Acceptance criteria

- [x] After a PDF import, `index.html` links **Documents ▸ PDF** with its count, with no message import or full redraw.
- [x] After document changes are drawn (**Update the pages** with document corrections waiting), the count is current.
- [x] A box with no messages imported yet still gets an index that links the PDFs.
- [x] A PDF import that adds nothing leaves the index as it is.

## Context

Requirements: R1, D5. `caixa/collectors/chattr.py` (`refresh(scope='index')`, `index_links`), `caixa/documents/view.py`, `caixa/collectors/pdfImport.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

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
- [x] done
## Completion report

- **Outcome:**
  - **A box with messages:** after an import job, when the index is Chattr's and the PDF count
    it shows differs from the box's, the index alone is redrawn with Caixa's links
    (`Service._index_follows_documents`, through the people-aware collector's
    `refresh(scope="index")`). An import that changes no count draws nothing.
  - **A box with no messages:** its small index is kept at the box's PDF count after every
    import, not only the first. It is still never recorded, so a later Chattr index is never
    removed as a stale document page.
  - **Document changes:** **Update the pages** already redraws Chattr's index with Caixa's
    links, so its count is current. Corrections do not change the count, and undo redraws
    everything.
  - **Failure:** a failure redrawing the index is a warning on the import ("Update the pages
    draws it"), not a failed job.
- **Files:** `caixa/documents/view.py` (`pdf_count`, `shown_count`, `chattrs_index`),
  `caixa/documents/pages.py`, `caixa/service.py`, `tests/test_documents_view.py` (5 new tests).
- **Errors:**
  - The first `chattrs_index` read only 4 KB, but Chattr's `<body>` comes some 20 KB in, after its
    styles. Caught before the commit; it now reads up to the body tag, with a test.
  - Found in review: an index failure would have failed an import whose documents were already
    filed. Fixed, with a test confirmed RED without the guard.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_documents_view.py
  tests/test_documents_pages.py tests/test_pdf_collector.py tests/test_service_jobs.py
  tests/test_undo.py tests/test_redraw_log.py tests/test_reset.py`: all passed (18, 13, 52 and
  20 across the runs). mypy: 8 errors, the baseline.

## Notes

Append-only running log. Each entry dated.

### 2026-11-30
Done: both tasks, plus a review fix (index failure is a warning).
