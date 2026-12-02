---
id: 20261202-04-the-pdf-page-as-the-documents-view
title: "The PDF page as the documents view"
type: feature
priority: medium
status: todo
created: 2026-12-02
updated: 2026-12-02
closed:
notes: ""
parent:
depends_on:
- 20261202-03-identities-with-only-documents-and-unmatched
subtasks: []
---

## Description

The PDF page becomes the documents view (R18): its author tiles and per-year pages go, and the
documents are rows from data pieces, grouped by the identity's category like everything else.

## Acceptance criteria

- [ ] No author tiles; the per-year author pages are no longer drawn (the files stay filed by year and author).
- [ ] Category buttons (All, Family, Friends, Business, Acquaintances, Unassigned, Unrecognized, each with its count) replace Matched / Unrecognized / Unassigned and count as the sidebar does.
- [ ] The documents are rows (date, title, identity with its category dot, tags) in date order, narrowed by category, year (several, as now), tags (Or / And) and the words typed; from data pieces, drawn only near the screen, so 2,000+ documents are light; first screen in the page.
- [ ] A row opens the PDF in the overlay (at the page, when it came from a search); its identity name links to the identity's page; an unmatched name links to its page in Unrecognized.
- [ ] The heat map, the five-year window with chevrons, Tags, search inside the documents and Ask work as approved.
- [ ] With scripts off the first rows and their links work; read-only shows no tool.
- [ ] Tests that pin the author tiles and pages (`tests/test_documents_view.py`, `web/tests/e2e-documents.test.ts`) are changed only with the maintainer's agreement, listed in Notes first (D18).
- [ ] Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - the PDF page, All (rows, category buttons)
  - a category chosen with a year and two tags
  - the page for a box of 2,000 documents scrolled to the middle
  - scripts off, and read-only

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen (where there is one) and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R18, D23. Caixa: `caixa/documents/view.py` (`view_context`), `pages.py`, `templates/documents.html`, `documents-index.js`, `author.html`; reuse Chattr's data pieces and windowed lists (`datapieces.py`, `index.js`'s `makeWall`).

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
- **UI review gate:**

## Notes

Append-only running log. Each entry dated.
