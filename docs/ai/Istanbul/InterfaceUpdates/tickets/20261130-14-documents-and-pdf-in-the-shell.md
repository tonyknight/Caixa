---
id: 20261130-14-documents-and-pdf-in-the-shell
title: Documents and PDF in the shell
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: Document pages in the shell; the list as data; documents as identity entries
parent:
depends_on:
- 20261130-07-data-files-and-the-loader
- 20261130-09-the-base-page-and-the-sidebar
subtasks: []
plan_status: done
---
## Description

Documents ▸ PDF in the shell: `PDF.html` and the author pages take the base page and sidebar,
the document list becomes data pieces, and documents give entries for identity pages.

## Acceptance criteria

- [x] `PDF.html` and the year and author pages share the shell's sidebar.
- [x] The document list loads from data pieces.
- [x] Documents give identity-page entries for authors (`author`) and identities named (`named`, `mentioned`).
- [x] Documents give their dashboard card.

## Context

Requirements: R7, R8. `caixa/documents/pages.py`, `view.py`, templates.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design:**

- **The sidebar for pages the shell does not draw:** `caixa.shell.draw.chrome(box)` gathers the
  sections' counts once, and gives each page its sidebar, brand and home link
  (`chrome(box)(page)`).
- **The documents' templates** (`documents.html`, `author.html`) extend `shell-base.html` (their
  styles after the shell's, their body in its `main`). `draw_documents` gives every page its
  chrome. The documents' template loader reads the shell's templates too.
- **The document list as data:** "Every document" is written as
  `Documents/PDF/.data/documents-<n>.js` (recorded with the document pages). `PDF.html` keeps
  the first 100 in the page for scripts off. `documents-index.js` loads the rest and draws the
  list in a `Caixa.list`, filtered by the same words and years.
- **Entries for identity pages** (`caixa/documents/entries.py`, used by ticket 15):
  `entries(box, person_id, page)` gives each document linked to the identity (`author`, `named`,
  `mentioned`) as `{t, source: "PDF", day, label, role, html}`. The `html` is a small card
  (title, date, how it names them, **Open**), its links from `page`.
- The documents' dashboard card exists already (ticket 10).

### T01: The sidebar on the document pages

- Files: `caixa/shell/draw.py` (`chrome`), `caixa/documents/pages.py`,
  `caixa/documents/templates/documents.html`, `author.html`; new
  `tests/test_shell_documents.py`.
- RED: `PDF.html` and an author's page have no sidebar.
- GREEN: `PDF.html`, an author's year page and the Unrecognized page carry the sidebar (PDF as
  current on `PDF.html`), the brand and `shell.js`. Their own controls and scripts are still
  there. The documents' existing page tests pass.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_documents.py
  tests/test_documents_pages.py tests/test_documents_view.py`, then `python -m mypy
  --python-version 3.12 caixa`.
- [x] done
### T02: The document list as data

- Files: `caixa/documents/pages.py`, `caixa/documents/view.py`, `templates/documents.html`,
  `templates/documents-index.js`; `tests/test_shell_documents.py`, `web/tests/shell-script.test.ts`.
- RED: there are no document pieces.
- GREEN:
  - the pieces hold every document (words, year, date, title, links);
  - `PDF.html` lists the first 100;
  - the script lists all of them from the pieces and filters them by a word;
  - the pieces are recorded, so reset removes them.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_documents.py
  tests/test_documents_view.py tests/test_reset.py`, `pnpm --dir web exec vitest run shell-script`,
  then mypy.
- [x] done
### T03: Documents as entries for identity pages

- Files: new `caixa/documents/entries.py`; `tests/test_shell_documents.py`.
- RED: there is no `entries`.
- GREEN:
  - an author's documents come with role `author`, a tagged one with `named`;
  - each has its day, its label and a card whose **Open** link reaches the PDF from
    `People/<Name>/<Name>.html`;
  - an identity with no documents has none.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_documents.py
  tests/test_identities_tags.py`, then mypy.
- [x] done
## Completion report

- **Outcome:**
  - **The sidebar on the document pages:** `chrome(box)` gives pages the shell does not draw
    their sidebar and brand. `documents.html` and `author.html` extend `shell-base.html`. The
    shell's base calls the box's span `box_span`, so it never meets a page's own `span`.
  - **Planned sources** are labels, not links, in the sidebar and on the dashboard: there is
    nothing to open yet.
  - **The document list as data:** every document is written in `Documents/PDF/.data/`
    (recorded with the document pages, so reset removes it). `PDF.html` lists the first 100.
    `documents-index.js` draws them all from the data in a `Caixa.list`, by the same filter,
    once the page has loaded (after the shell's script).
  - **`caixa/documents/entries.py`:** `entries(box, person_id, page)` gives each document linked
    to an identity as `{t, source, role, day, label, html}`. The card shows the title (to its card
    on the author's page), the date, how it names them, and **Open**, all escaped, with links from
    the identity's page.
  - **The dashboard card** for documents came with ticket 10.
- **Files:** `caixa/shell/draw.py`, `templates/shell-base.html`, `templates/index.html`;
  `caixa/documents/pages.py`, `templates/documents.html`, `author.html`, `documents-index.js`;
  new `caixa/documents/entries.py`; new `tests/test_shell_documents.py` (4);
  `tests/test_documents_view.py` (it draws the shell before following the sidebar's links);
  `web/tests/shell-script.test.ts` (1 new).
- **Errors:**
  - the author pages' `span` met the shell's (renamed `box_span`);
  - `chrome`'s type did not know its second argument is optional;
  - the link test followed sidebar links to pages only the shell draws, and to planned sources;
  - `card()` needed more of a document than an entry has (its id is now worked out directly).
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_documents.py
  tests/test_documents_pages.py tests/test_documents_view.py tests/test_reset.py
  tests/test_web_server.py tests/test_shell_*.py tests/test_identities_tags.py`: all passed.
  `pnpm --dir web exec vitest run shell-script e2e-documents`: 20 and 8 passed. mypy: 8 errors,
  the baseline.
- **Review:** clean. With the sidebar's counts on every document page, an import that changes
  a count rewrites the document pages (about 1,600 small files for the maintainer); noted for the
  full-scale budget (D14).

## Notes

Append-only running log. Each entry dated.
