---
id: 20261202-05-names-to-match-match-all-that-have-a-suggestion
title: "Names to match: match all that have a suggestion"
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

A first import leaves many names waiting; the ones with an obvious match should take one click (R17).

## Acceptance criteria

- [ ] Names to match has **Match all that have a suggestion**; it asks first, saying how many names it will match, and matches only those whose reason is the same name, or the same without a company suffix (never "close to it", or by shared items).
- [ ] It acts on the tab chosen (All or one source), keeps one count in the sidebar, tabs, footer and Needs you, and each matched row shows its decision with Undo.
- [ ] What is matched takes the identity's category and subcategory (R17).
- [ ] Only when served; from disk nothing shows; read-only shows nothing.
- [ ] Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - Names to match with the button, its question (the count), and the rows matched with Undo

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen (where there is one) and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R17, R10. Chattr: `index.js` (the names view); Caixa: `caixa/identities/names.py`, `service.py` (`identities.match`).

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
