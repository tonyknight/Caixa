---
id: 20261130-12-authoring-on-the-identities-pages
title: Authoring on the identities pages
type: feature
priority: medium
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on:
- 20261130-11-identities-pages
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

Today's index authoring, ported to the identities pages, plus setting an identity's kind.

## Acceptance criteria

- [ ] Served, select (⌘-click, Shift, a box drawn around tiles), move to a category or subcategory (drag or buttons), merge by drag, rename, delete, name Unrecognized handles, and add, rename and remove subcategories all work.
- [ ] The work bar and **Update the pages** work as today.
- [ ] The kind of the selected identities can be set.
- [ ] Each authoring action is tested against the service calls it makes; today's index end-to-end tests move to the shell in ticket 20 (two modes, end to end).

## Context

Requirements: R6. Chattr's `index.js` (behaviour to port), `caixa/service.py` (`people.*`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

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

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
