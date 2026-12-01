---
id: 20261201-03-kinds-on-the-index
title: "Kinds on the index"
type: feature
priority: medium
status: todo
created: 2026-12-01
updated: 2026-12-01
closed:
notes: ""
parent:
depends_on:
- 20261201-01-the-sidebar-regrouped
subtasks: []
---

## Description

Show identities' kinds on the index (R6, D3): Caixa passes each identity's kind to Chattr with its
category; a business's or organization's face is square; kind chips filter the view; and, served,
the selected identities' kind can be set among the actions that appear with a selection.

## Acceptance criteria

- [ ] Kinds reach Chattr from the master (like `categories`); Chattr on its own treats everyone as a person.
- [ ] Square faces for businesses and organizations; each tile keeps its own colour.
- [ ] Kind chips: All kinds, People, Businesses, Organizations, only for kinds the box holds; they combine with the category views.
- [ ] Served: with a selection, **Kind** sets person, business or organization (`people.kind`), and the change waits for Update the pages as other changes do.
- [ ] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - All with people and businesses mixed
  - Businesses chip on, within Business
  - served: two tiles selected, the selection's actions with Kind

Save them in `tickets/screenshots/<ticket-id>/`, each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R6, D3. Add back the service method `people.kind` from the withdrawn ticket 12
(`caixa/service.py`, test in `tests/test_shell_identities.py`) at `5f2c6f5` (the last commit with the withdrawn shell; `git show 5f2c6f5:<path>`). Chattr: `index.html`
tiles, `index.js` (selection and the footer's actions). Mockup: Identities in the mockups (*Caixa box pages at scale: mockups*, https://claude.ai/artifact/AkN2rAiLkv9L4RTSa2iug4).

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
