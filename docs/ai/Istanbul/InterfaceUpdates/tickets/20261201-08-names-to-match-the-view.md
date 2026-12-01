---
id: 20261201-08-names-to-match-the-view
title: "Names to match, the view"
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

Add Names to match as a view of the index (`#names`), shown when served, as the mockup's matching
screen shows (R10). The service and CLI exist (ticket 05).

## Acceptance criteria

- [ ] The mockup's table: Name found (and its items), Where, Best match (and why), Choose: **Match** as the main button, **Another…**, **New identity** (with its kind), **Just a tag**. A decided row shows the decision and **Undo**.
- [ ] Tabs by source; one count of the names waiting, the same in the sidebar (under Unrecognized), the tabs and Needs you.
- [ ] A word tag is matched only by name (same name, an alias, a close spelling), never by who shares its documents; with no match its usual choice is Just a tag.
- [ ] From disk the view and its sidebar entry do not show.
- [ ] Unrecognized's own naming (drag and drop, suggestions as you type) is unchanged.
- [ ] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - served: All tab with authors and tags
  - Tags in file names tab
  - a row matched, with Undo
  - Another… choosing an identity

Save them in `tickets/screenshots/<ticket-id>/`, each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R10, D9. Caixa: `caixa/identities/names.py` (`_best`: limit co-occurrence to authors),
`caixa/service.py` (`identities.*`). Chattr: `index.html`, `index.js`. Mockup: Matching in the mockups (*Caixa box pages at scale: mockups*, https://claude.ai/artifact/AkN2rAiLkv9L4RTSa2iug4).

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
