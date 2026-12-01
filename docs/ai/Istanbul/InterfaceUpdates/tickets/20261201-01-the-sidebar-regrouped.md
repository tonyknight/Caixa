---
id: 20261201-01-the-sidebar-regrouped
title: "The sidebar regrouped"
type: feature
priority: medium
status: todo
created: 2026-12-01
updated: 2026-12-01
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

Regroup the sidebar of Chattr's index as the approved design shows (R5, D2), keeping everything it
does today: the chevrons that fold categories, subcategories and Mail's accounts, each category's
colour dot, add/rename/remove of subcategories, and drag and drop onto categories.

## Acceptance criteria

- [ ] The sidebar reads: **Dashboard**; **Caixa**: All, Unrecognized, Unassigned; **Identities**: Family, Friends, Business, Acquaintances with their subcategories; **Collections**: Group Texts (was Groups), Mail with its accounts and labels, Documents ▸ PDF (from Caixa's links).
- [ ] The heading "Conversations" is gone; nothing is shown for sources the box does not hold (D17).
- [ ] Chevrons, colour dots, folding state remembered, subcategory tools and drag and drop work as today.
- [ ] The sidebar is a template part Chattr renders on the index and that Caixa can render on its document pages (used in the PDF ticket).
- [ ] Dashboard is the first entry; until the dashboard ticket it opens All as today.
- [ ] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - the index, All selected, all folds open
  - Family with two levels of subcategories, a fold closed
  - Mail with its accounts and labels open
  - served: a tile dragged over a category (drop highlight)

Save them in `tickets/screenshots/<ticket-id>/`, each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R5, D2, D16, D17. Chattr: `tools/chattr/src/chattr/templates/index.html` (the `<nav class="sidebar">`),
`index.js` (folding, drops), `pages.py` (`render_index`, `links`). Caixa: `caixa/documents/view.py`
(`index_links`). Mockup screens: Main and Identities in the mockups (*Caixa box pages at scale: mockups*, https://claude.ai/artifact/AkN2rAiLkv9L4RTSa2iug4).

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
