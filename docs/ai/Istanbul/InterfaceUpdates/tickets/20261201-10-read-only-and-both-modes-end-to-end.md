---
id: 20261201-10-read-only-and-both-modes-end-to-end
title: "Read-only and both modes, end to end"
type: feature
priority: medium
status: todo
created: 2026-12-01
updated: 2026-12-01
closed:
notes: ""
parent:
depends_on:
- 20261201-02-the-dashboard
- 20261201-06-the-identity-page
- 20261201-07-the-pdf-page
- 20261201-08-names-to-match-the-view
- 20261201-09-find
subtasks: []
---

## Description

Make sure the pages work in both modes (R12): from disk and served, with tools hidden when the box is
read-only, and add Playwright checks of what the gates approved, beside today's tests.

## Acceptance criteria

- [ ] `box.status` says `read_only`; with `caixa serve --read-only` no tool shows on any page.
- [ ] Every page opens from `file://` and served with no script error; with scripts off, links and first screens work.
- [ ] Playwright checks keep what the gates approved (sizes, colours, what is hidden), added beside today's tests, none of which is changed.
- [ ] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - read-only: the index served, a tile hovered (no tools)
  - read-only: an identity page served
  - scripts off: the index and an identity page

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R12. `box.status`'s `read_only` from the withdrawn ticket 20 (`caixa/box.py`) at `5f2c6f5` (the last commit with the withdrawn shell; `git show 5f2c6f5:<path>`).
`web/tests/e2e-support.ts` (`startCaixa` can take arguments, as in the withdrawn version).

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
