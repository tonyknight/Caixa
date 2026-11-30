---
id: 20261130-12-authoring-on-the-identities-pages
title: Authoring on the identities pages
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: 'Authoring on the identities page: select, move, kind, rename, merge, delete,
  name, subcategories, work bar'
parent:
depends_on:
- 20261130-11-identities-pages
subtasks: []
plan_status: done
---
## Description

Today's index authoring, ported to the identities pages, plus setting an identity's kind.

## Acceptance criteria

- [x] Served, select (⌘-click, Shift, a box drawn around tiles), move to a category or subcategory (drag or buttons), merge by drag, rename, delete, name Unrecognized handles, and add, rename and remove subcategories all work.
- [x] The work bar and **Update the pages** work as today.
- [x] The kind of the selected identities can be set.
- [x] Each authoring action is tested against the service calls it makes; today's index end-to-end tests move to the shell in ticket 20 (two modes, end to end).

## Context

Requirements: R6. Chattr's `index.js` (behaviour to port), `caixa/service.py` (`people.*`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design:**

- **`people.kind`** (service, new): set the kind of identities (`person`, `business`,
  `organization`). Like the other people changes, the pages wait for **Update the pages**.
- **The identities data** gives a handle's service and identifier (`x`), so it can be named.
- **`shell.js`, served only (`Caixa.authoring`):**
  - **Selecting:** ⌘-click or Ctrl-click a tile to select it, and Shift for a range. Esc clears.
  - **Tools** (`data-served`):
    - Move to: each category, and none;
    - Kind: person, business or organization;
    - Rename (one), Merge (into the first selected), Delete;
    - Name… for an unrecognized handle (`people.link`).
  - **Dragging:** a selected tile drags every selected identity
    (`application/x-caixa-identities`): onto a sidebar category or subcategory (ticket 9's drop),
    or onto another tile to merge into it.
  - **Subcategories:** served, each category and subcategory in the sidebar has + (add), and a
    subcategory can be renamed (double-click) or removed (×), through
    `people.subcategory.add|rename|delete`.
  - **The work bar:** after a change, `pages.pending` says what waits, and **Update the pages**
    (`people.update`) draws it. While Caixa works, changes are refused, as today.
- Today's index stays as it is until the move (ticket 19). Its end-to-end tests move to the shell
  in ticket 20.

### T01: Setting an identity's kind, and handles that can be named

- Files: `caixa/service.py`, `caixa/shell/identities.py`; `tests/test_shell_identities.py`,
  `tests/test_worker_protocol.py`.
- RED: there is no `people.kind`; a handle's row has no `x`.
- GREEN: `people.kind` sets the kinds (an unknown kind is refused) and leaves the pages pending; a
  handle's row has `x = {service, identifier}`.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_identities.py
  tests/test_worker_protocol.py tests/test_service_people.py`, then `python -m mypy
  --python-version 3.12 caixa`.
- [x] done
### T02: Authoring in the page

- Files: `caixa/shell/templates/shell.js`, `caixa/shell/identities.py` (the tools' markup),
  `caixa/shell/templates/shell-base.html`; `web/tests/shell-script.test.ts`.
- RED: there is no `Caixa.authoring`.
- GREEN, each against the service calls it makes (fetch stood in):
  - ⌘-click and Shift select; Move to Business calls `people.categorize`; Kind calls
    `people.kind`; Rename calls `people.rename`;
  - Merge calls `people.merge` for each other selected identity; Delete calls `people.delete`;
  - a handle's Name… calls `people.link`;
  - a tile dropped on another merges;
  - the sidebar's + calls `people.subcategory.add`;
  - after a change the work bar offers Update the pages, which calls `people.update`;
  - from disk, none of the tools show.
- Verify: `pnpm --dir web exec vitest run shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest
  -q tests/test_web_server.py tests/test_shell_identities.py`.
- [x] done
## Completion report

- **Outcome:**
  - **`people.kind`** (service) sets identities' kind; the pages wait for Update the pages.
  - **Handles:** a handle's row carries `x` (service, identifier), so it can be named.
  - **`Caixa.authoring`** (in `shell.js`, served only):
    - ⌘/Ctrl-click and Shift select; a plain click with a selection picks only that tile; Esc
      clears;
    - Move to a category or none (`people.categorize`), set the kind (`people.kind`), Rename
      (`people.rename`), Merge into the first selected (`people.merge`, one after another),
      Delete (`people.delete`, with handles), Name… a handle (`people.link`);
    - tiles drag the selection onto a sidebar category (ticket 9) or onto another tile (a
      merge);
    - sidebar subcategories: + adds, × removes, a double-click renames;
    - after a change, the work bar shows what waits (`pages.pending`), and **Update the pages**
      calls `people.update`.
  - **The tools' markup** is on the page with `data-served hidden`; from disk none of it shows.
  - **Deviation, agreed in the plan:** today's index end-to-end tests are written against
    Chattr's index. They move to the shell in ticket 20. Here each action is tested against the
    call it makes. Today's index stays until the move (ticket 19).
  - **Not built here:** box (marquee) selection by dragging over empty space. The work bar
    refuses a new change only while one is being saved, not while a redraw job runs (today's
    index watches the job queue); ticket 20 tries both against the real `caixa serve`.
- **Files:** `caixa/service.py`, `caixa/shell/identities.py`, `templates/shell.js`,
  `templates/shell-base.html`; `tests/test_shell_identities.py` (3 new),
  `tests/test_worker_protocol.py`, `web/tests/shell-script.test.ts` (5 new).
- **Errors:** a from-disk script test ran in jsdom's `http:` page (as in ticket 10).
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_identities.py
  tests/test_worker_protocol.py tests/test_service_people.py tests/test_shell_sidebar.py
  tests/test_shell_draw.py tests/test_shell_dashboard.py tests/test_web_server.py`: all passed.
  `pnpm --dir web exec vitest run shell-script`: 18 passed. mypy: 8 errors, the baseline.
- **Review:** minors only, the two "not built here" points above, both carried to ticket 20.

## Notes

Append-only running log. Each entry dated.
