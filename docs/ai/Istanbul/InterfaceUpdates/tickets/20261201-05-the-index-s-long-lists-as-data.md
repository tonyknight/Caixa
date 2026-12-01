---
id: 20261201-05-the-index-s-long-lists-as-data
title: "The index's long lists as data"
type: feature
priority: medium
status: todo
created: 2026-12-01
updated: 2026-12-01
closed:
notes: ""
parent:
depends_on:
- 20261201-04-the-filter-sort-and-letter-rail
subtasks: []
---

## Description

Keep `index.html` small at any size (R3, D6, D11): the identity tiles, the groups and the mail list are
written as data pieces beside the index and loaded by the page; each view's first screen stays in
the HTML; only what is on screen is drawn. Nothing looks or behaves differently.

## Acceptance criteria

- [ ] Pieces of at most 2 MB, each `Caixa.piece({...});`, in a hidden `.data/` folder beside `index.html`, written only when changed.
- [ ] From disk they load by script tag; served, by fetch, under the box's current policy (`web.PAGE_SCRIPTS` unchanged in spirit).
- [ ] Each view's first screen is in the HTML; with scripts off, it and every link work.
- [ ] At most about 500 tiles are in the page; 5,000 scroll smoothly; selection, drag, merge and naming work across the whole list.
- [ ] `index.html` stays under 300 KB on a synthetic box with 5,000 identities and 20,000 mail conversations.
- [ ] A missing piece is named on the page; the rest works.
- [ ] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - All before and after, side by side (should look the same)
  - the synthetic 5,000-identity box scrolled to the middle
  - Mail before and after
  - scripts off: All's first screen

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R3, R15, D6, D11, D14. Reuse the withdrawn writer `caixa/shell/data.py` (`pieces`) and the loader and
virtual list (`Caixa.piece`, `Caixa.load`, `Caixa.list`) in `caixa/shell/templates/shell.js` at
`5f2c6f5` (the last commit with the withdrawn shell; `git show 5f2c6f5:<path>`), moved into Chattr (it draws the index). Chattr: `pages.py` (`render_index`), `index.js`.
Safari loading from disk is checked by the maintainer at this gate.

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
