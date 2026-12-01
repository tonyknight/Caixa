---
id: 20261130-20-two-modes-end-to-end
title: Two modes, end to end
type: chore
priority: medium
status: in-progress
created: 2026-11-30
updated: 2026-12-01
closed:
notes: ''
parent:
depends_on:
- 20261130-19-existing-boxes-move-to-the-shell
subtasks: []
plan_status: in-progress
current_task: T04
---
## Description

The two modes end to end, in Chromium: every shell page from `file://` and through `caixa serve`,
with scripts off, and with the read-only flag.

## Acceptance criteria

- [ ] Every shell page opens from `file://` and through `caixa serve`, with authoring only when served and not read-only.
- [ ] With scripts off, every link works and each list shows its first page.
- [ ] Playwright end-to-end tests cover both modes.

## Context

Requirements: R12.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T04

**Design:** the shell's pages are tried end to end in Chromium (Playwright, `--trace off`):

- from `file://`;
- through `caixa serve`, also with `--read-only`;
- with scripts off.

First, the deviations carried here are built: from ticket 12, the pause while Caixa works and box
selection; from ticket 15, a calendar week that jumps, and groups in common. The old index's
end-to-end tests, written against Chattr's index, are replaced by tests of the same behaviour on
the shell.

### T01: Changes wait while Caixa works; a read-only box shows no tools

- Files: `caixa/shell/templates/shell.js`, `caixa/box.py` (`box.status` says `read_only`);
  `web/tests/shell-script.test.ts`.
- RED: there is no pause, and no read-only flag.
- GREEN:
  - while a job is queued or running, the work bar says what Caixa is doing, Update is disabled
    and every change is held;
  - once idle, the page shows what Caixa drew;
  - with `read_only`, no tool shows and no change is sent;
  - with no answer from Caixa, no tool shows.
- Verify: `pnpm --dir web exec vitest run shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest
  -q tests/test_service_box.py tests/test_web_server.py`.
- [x] done
### T02: Box selection

- Files: `caixa/shell/templates/shell.js`, `shell-base.html`.
- GREEN: dragging over empty space in the tiles draws a box, and the tiles it touches are
  selected (with ⌘, added to the selection). Tried in T04's Playwright test, since jsdom has no
  layout.
- [x] done
### T03: The identity page's calendar and groups in common

- Files: `caixa/shell/identity_page.py`, `templates/identity.html`, `shell.js`;
  `tests/test_shell_identity_page.py`, `web/tests/shell-script.test.ts`.
- GREEN:
  - a week in the calendar shows that year and scrolls to the week's first entry;
  - the manifest's `together` lists the groups an identity shares items with, beside identities.
- [x] done
### T04: End to end, in both modes

- Files: new `web/tests/e2e-box.test.ts`; the old index tests (`e2e-categories.test.ts`, and the
  index parts of `e2e-people`, `e2e-browse` and `e2e-documents`) replaced by tests of the same
  behaviour on the shell.
- GREEN:
  - every shell page opens from `file://` and served, with no script error;
  - with scripts off, every link lands and each list shows its first page;
  - served: authoring on the identities page (select, ⌘ and Shift, box selection, drag onto a
    category, subcategories, merge by drop, the pause), Names to match, the identity page's
    filters and calendar, and find;
  - with `--read-only`, no tool.
- Verify: `pnpm --dir web exec vitest run e2e-box e2e-people e2e-browse e2e-documents`.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
