---
id: 20261202-03-identities-with-only-documents-and-unmatched
title: "Identities with only documents, and unmatched names, on the index"
type: feature
priority: medium
status: todo
created: 2026-12-02
updated: 2026-12-02
closed:
notes: ""
parent:
depends_on:
- 20261202-02-names-match-nothing-is-guessed
subtasks: []
---

## Description

The index lists every identity, whatever its sources, and an unmatched name from any source is in
Unrecognized with the same tools (R17, D23, D26). It starts with a **spike**: how Chattr, which draws
tiles and pages from messages, draws an identity with none. If the spike is not small, the design is
brought back to the maintainer before more is built.

## Acceptance criteria

- [ ] A program using Chattr passes it the identities it knows that have no messages (`overview`), and Chattr draws their tiles in All, Unassigned and their category, counted in the sidebar, in the filter, sort and letter rail, with their items by source in the hover (PDF among them).
- [ ] Their identity page is the same page (R8), the documents being its entries (dated, under PDF), with the left bar, calendar, chips and tools as for any identity.
- [ ] A pending PDF name is a tile in Unrecognized: name, its documents counted, the naming field (type to match an identity or name a new one), drag onto a person to merge, and a page listing its documents; matching it moves its documents to the identity and the identity's category follows.
- [ ] Dragging an identity (with or without messages) onto another merges them (`people.merge`), refiling documents as today.
- [ ] The sidebar counts, the Dashboard's numbers and the identity tiles agree with each other; every number is what the page it leads to shows.
- [ ] The index stays small: these tiles come from the data pieces like the others (R3).
- [ ] Tests that pin the old model are changed only with the maintainer's agreement, listed in Notes first (D18).
- [ ] Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - All with identities that have only documents (and their hover)
  - an identity's page that lists only documents
  - Unrecognized with a PDF name: the naming field with suggestions, then matched, and the category it takes
  - Unassigned and Business counts in the sidebar beside the tiles

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen (where there is one) and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R17, D23, D26. Chattr: `render.py` (`PageSpec`, `Renderer.pages`), `pages.py` (`_card`, `_index`, `render_pages`), `templates/page.html`, `index.js`. Caixa: `caixa/dashboard.py`, `caixa/documents/people.py` (`person_links`), `caixa/identities/names.py`.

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
