---
id: 20261130-20-two-modes-end-to-end
title: Two modes, end to end
type: chore
priority: medium
status: done
created: 2026-11-30
updated: 2026-12-01
closed: 2026-12-01
notes: ''
parent:
depends_on:
- 20261130-19-existing-boxes-move-to-the-shell
subtasks: []
plan_status: done
---
## Description

The two modes end to end, in Chromium: every shell page from `file://` and through `caixa serve`,
with scripts off, and with the read-only flag.

## Acceptance criteria

- [x] Every shell page opens from `file://` and through `caixa serve`, with authoring only when served and not read-only.
- [x] With scripts off, every link works and each list shows its first page.
- [x] Playwright end-to-end tests cover both modes.

## Context

Requirements: R12.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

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
- [x] done
## Completion report

- **Outcome:**
  - **Changes wait while Caixa works:** a served page watches Caixa's jobs. While one is queued
    or running, the work bar says what Caixa is doing, Update is disabled and every change
    (authoring, the identity page's tools, matching, a drop on the sidebar) is held. Once idle,
    the page reloads to show what Caixa drew, and asking for Update looks at once.
  - **A read-only box shows no tools:** `box.status` says `read_only`. A served page asks once
    before any tool shows. Read-only, or with no answer, no tool shows and no change is sent.
    The pages, their data and searching inside documents still work.
  - **Box selection:** a drag over empty space among the tiles selects every tile it touches
    (with ⌘, added to the selection).
  - **The identity page:** a week in the calendar shows its year and jumps to its first entry;
    "In common" lists the groups beside the identities.
  - **End to end** (`web/tests/e2e-box.test.ts`, 8 tests on a real box of WhatsApp, voicemail
    and PDFs):
    - every shell page from `file://` and served, with no script error;
    - with scripts off, every link lands and each list shows its first page;
    - served: ⌘, Shift and box selection, a drag onto a category, the work bar and the pause,
      the redrawn page, merge by drop, a subcategory made, renamed and removed, Names to match
      (a tag kept and undone), the identity page's filters, calendar and tools, and find (by
      letters from disk, inside documents served);
    - with `--read-only`, the pages and no tool.
  - **The old index's tests** (`e2e-categories.test.ts`) are retired, replaced by these. The
    index parts of `e2e-people`, `e2e-browse`, `e2e-documents` and `e2e-voicemail` now check the
    same behaviour on the shell.
  - **Bugs found on the way:**
    - The shell's `.pill` style overrode `hidden`, so Needs you's served-only buttons showed
      from disk. `[hidden]` now always wins.
    - A drop onto the sidebar did not show the work bar.
- **Files:**
  - `caixa/box.py`;
  - `caixa/shell/identity_page.py`, `templates/shell.js`, `templates/shell-base.html`;
  - `tests/test_shell_identity_page.py` (1 new);
  - `web/tests/shell-script.test.ts` (3 new);
  - new `web/tests/e2e-box.test.ts`;
  - `web/tests/e2e-support.ts` (`startCaixa` takes arguments);
  - `e2e-people`, `e2e-browse`, `e2e-documents`, `e2e-voicemail`;
  - `e2e-categories.test.ts` removed.
- **Errors:**
  - Script tests share one `Caixa` object across pages, so a start-up check from an earlier
    page could reach a later one. A page's check now does nothing once a newer page's script
    has taken over.
  - A headless browser downloads PDFs, so find's "inside documents" link is checked by its
    address.
- **Verify:**
  - `pnpm --dir web exec vitest run shell-script`: 33 passed.
  - Every e2e file, run in groups (`e2e-box`, `e2e-people`, `e2e-browse`, `e2e-documents`,
    `e2e-layout`, `e2e-reset`, `e2e-voicemail`, `e2e-wizard`, `e2e-translation`, `e2e`,
    `e2e-shell`, `e2e-session`, `e2e-sort-mail`, `e2e-clean-mail`): all pass. `e2e-box` passed
    twice in a row.
  - `tests/test_shell_identity_page.py`, `tests/test_service_box.py`, `tests/test_web_server.py`:
    pass. mypy: 8 errors, the baseline.
- **Review:** minors only.
  - Safari is the maintainer's, recorded in the testing guide (ticket 21).
  - Dropping a handle from Unrecognized onto a category is covered by the script tests, not end
    to end.
  - "Reset" keeps its chosen meaning: with nothing chosen, everything shows; the first opening
    chooses the latest year.

## Notes

Append-only running log. Each entry dated.
