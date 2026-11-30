---
id: 20261130-11-identities-pages
title: Identities pages
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: 'People/People.html: views, filter, kinds, sort, letters, virtual tiles'
parent:
depends_on:
- 20261130-07-data-files-and-the-loader
- 20261130-09-the-base-page-and-the-sidebar
subtasks: []
plan_status: done
---
## Description

The identities pages: All, Unrecognized, Unassigned, the categories and subcategories as views of
`People/People.html`, from the identities data.

## Acceptance criteria

- [x] `People/People.html#<view>` shows each view from one data set.
- [x] A filter by name, handle or alias; kind chips; sorting by name, most items or latest; a letter rail.
- [x] 5,000 identities scroll with no more than about 500 tiles in the page.
- [x] Each tile links to the identity's page.

## Context

Requirements: R6, D12. `caixa/shell/`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design:**

- **`caixa/shell/identities.py` (new):** the section All draws `People/People.html`, and its data
  is the identities list. One row per identity:
  - its fields: `i` id, `n` name, `k` kind, `c` category (`""` unassigned), `s` subcategory, `t`
    items, `y` first and last year, `a` the other names and handles to filter by, `h` its
    page's link from `People/People.html` (`<Name>/<Name>.html`);
  - the rows come from the people of the box (never the owner), the handles no one is named for
    (category `unrecognized`, with the handle as `a`), and the authors waiting for an identity
    (`unrecognized`);
  - items and years come from `item_people` and `items`.
- **The page:**
  - a filter box (name, handle or alias), kind chips (All kinds, People, Businesses,
    Organizations), sort (Name, Most items, Latest), a letter rail, and the tiles in a scrolling
    list;
  - the subcategory tree (`data-subs`, each subcategory's parent) lets a subcategory's view hold
    its own subcategories' identities too;
  - with scripts off, the first 100 identities by name are links in the page.
- **`shell.js` (`Caixa.identities`):**
  - it reads the view from the address (`#all`, `#unrecognized`, `#unassigned`, a category,
    `#sub-<id>`) and follows it on `hashchange`. All shows everyone but the unrecognized, as
    today's index does;
  - it applies the filter, the kind and the sort, and draws tiles in rows through `Caixa.list`
    (so at most 500 tiles are in the page);
  - a letter jumps to the first name with it;
  - a tile links to the identity's page.
- **The heading** names the view, and the count shows how many it holds.

### T01: The identities page and its data

- Files: new `caixa/shell/identities.py`; `caixa/shell/builtin.py`; new
  `tests/test_shell_identities.py`.
- RED: `People/People.html` is not drawn.
- GREEN:
  - the page and `People/.data/identities-1.js` are drawn;
  - each person has a row with their kind, category, subcategory, items and years, and a link to
    their page;
  - an unresolved handle and a waiting author are rows in `unrecognized`;
  - the owner is not a row;
  - the first 100 by name are links in the page;
  - the subcategory tree is in `data-subs`.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_identities.py tests/test_shell_draw.py
  tests/test_shell_sidebar.py`, then `python -m mypy --python-version 3.12 caixa`.
- [x] done
### T02: Views, filter, kinds, sort and the letter rail

- Files: `caixa/shell/templates/shell.js`; `web/tests/shell-script.test.ts`.
- RED: there is no `Caixa.identities`.
- GREEN, with 5,000 identities stood in:
  - `#family` shows only Family's, and a subcategory's view includes its own subcategories';
  - All leaves out the unrecognized;
  - the filter finds an identity by an alias;
  - the Businesses chip keeps businesses;
  - Most items puts the busiest first;
  - a letter scrolls to its first name;
  - at most 500 tiles are in the page.
- Verify: `pnpm --dir web exec vitest run shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest
  -q tests/test_web_server.py tests/test_shell_identities.py`.
- [x] done
## Completion report

- **Outcome:**
  - **`caixa/shell/identities.py`:** All draws `People/People.html`, with the identities list as
    data in `People/.data/`. Each row holds:
    - id, name, kind, category, subcategory, items, years, other names and handles;
    - the link to its page (`People/<Name>/<Name>.html`, named by Chattr's `safe_name`, so it
      reaches today's person pages and the identity pages of ticket 15).
  - **The rows** are the box's people (not the owner), the handles no one is named for, and the
    authors waiting (both `unrecognized`).
  - **Without scripts:** the first 100 by name are links. The subcategory tree is in
    `data-subs`.
  - **`Caixa.identities`** (in `shell.js`):
    - the view from the address (All leaves out the unrecognized, as today's index does; a
      subcategory's view includes its own);
    - the filter by name, handle or alias (accents aside), kind chips, and sort by name, most
      items or latest;
    - a letter rail;
    - tiles in rows of a `Caixa.list` (at most 500 rows in the page).
- **Files:** new `caixa/shell/identities.py`; `caixa/shell/builtin.py`,
  `templates/shell-base.html`, `templates/shell.js`; new `tests/test_shell_identities.py` (4);
  `web/tests/shell-script.test.ts` (4 new).
- **Errors:** `markupsafe.escape` also encoded the JSON's double quotes in the attributes, so a
  small escaper (`attribute`) escapes only what a single-quoted attribute needs.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_identities.py
  tests/test_shell_draw.py tests/test_shell_sidebar.py tests/test_shell_dashboard.py
  tests/test_shell_data.py tests/test_shell_sections.py tests/test_web_server.py`: all passed.
  `pnpm --dir web exec vitest run shell-script`: 13 passed. mypy: 8 errors, the baseline.
- **Review:** clean. A handle's or waiting author's tile has no page of its own yet; naming them
  is tickets 12 and 17.

## Notes

Append-only running log. Each entry dated.
