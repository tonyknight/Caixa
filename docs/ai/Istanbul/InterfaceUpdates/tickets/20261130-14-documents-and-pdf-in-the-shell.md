---
id: 20261130-14-documents-and-pdf-in-the-shell
title: Documents and PDF in the shell
type: feature
priority: medium
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on:
- 20261130-07-data-files-and-the-loader
- 20261130-09-the-base-page-and-the-sidebar
subtasks: []
plan_status: in-progress
current_task: T03
---
## Description

Documents ▸ PDF in the shell: `PDF.html` and the author pages take the base page and sidebar,
the document list becomes data pieces, and documents give entries for identity pages.

## Acceptance criteria

- [ ] `PDF.html` and the year and author pages share the shell's sidebar.
- [ ] The document list loads from data pieces.
- [ ] Documents give identity-page entries for authors (`author`) and identities named (`named`, `mentioned`).
- [ ] Documents give their dashboard card.

## Context

Requirements: R7, R8. `caixa/documents/pages.py`, `view.py`, templates.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T03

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

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
