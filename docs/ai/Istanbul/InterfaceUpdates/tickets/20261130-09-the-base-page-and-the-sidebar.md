---
id: 20261130-09-the-base-page-and-the-sidebar
title: The base page and the sidebar
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: 'Sidebar: subcategories, accounts, span, served drop targets'
parent:
depends_on:
- 20261130-06-the-section-contract-and-the-shell-s-drawing
- 20261130-07-data-files-and-the-loader
subtasks: []
plan_status: done
---
## Description

The base page every shell page shares: the sidebar (Caixa, Identities, Collections) with counts,
the find box and the work bar.

## Acceptance criteria

- [x] The sidebar shows Caixa (All, with Unrecognized and Unassigned under it), Identities (the four categories and their subcategories) and Collections (Group Texts, Mail with its accounts, Documents ▸ PDF).
- [x] Counts are the same on every shell page.
- [x] Served, categories and subcategories accept dropped identities, as today.
- [x] The page works from `file://` and through `caixa serve`.

## Context

Requirements: R5, D2. `caixa/shell/templates/`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design:**

- **Children of a section, per box:** `Section.children(box) -> [Child]`. A `Child` has a key, a
  label, a page, a count, a depth, and the attributes a drop target needs (`category`, `sub`).
  - The four categories list their subcategories, two levels deep, by name, as today's index
    does (`master.subcategories()`), each `People/People.html#sub-<id>` with the people in it and
    in its own subcategories.
  - Mail lists its accounts (`accounts`, with their conversations in `mail_threads`), each
    `Mail/<account>/<account>.html` (drawn in ticket 13).
- **The sidebar** draws children under their section, indented by depth. Every identity
  category and subcategory carries `data-category` (and `data-sub`): a drop target when served.
  The counts are gathered once per draw, so every page shows the same.
- **The brand** shows the box's span of years, from its items' first and last dates.
- **`shell.js`, served only:** a category or subcategory accepts dropped identities (the drag
  carries `application/x-caixa-identities`, a JSON list of identity ids) and calls
  `people.categorize` through `/api/caixa/rpc`. From disk nothing is a drop target. The
  identities pages (tickets 11 and 12) start the drag.

### T01: Subcategories, accounts and the span in the sidebar

- Files: `caixa/shell/sections.py`, `caixa/shell/builtin.py`, `caixa/shell/draw.py`,
  `caixa/shell/templates/shell-base.html`; new `tests/test_shell_sidebar.py`.
- RED: a subcategory and a mail account are not in the sidebar; the brand has no span.
- GREEN:
  - Family shows its subcategory and that one's own, one level deeper, each with its count and
    `data-category`/`data-sub`;
  - Mail shows each account with its conversations;
  - the brand shows `2019–2024` for a box whose items span those years;
  - the same counts appear on the dashboard and on a section's page.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_sidebar.py tests/test_shell_draw.py
  tests/test_shell_sections.py`, then `python -m mypy --python-version 3.12 caixa`.
- [x] done
### T02: Dropping identities on a category, served

- Files: `caixa/shell/templates/shell.js`; `web/tests/shell-script.test.ts`.
- RED: a drop on a category calls nothing.
- GREEN: served, a drop of identities 3 and 7 on Family's subcategory 12 calls
  `people.categorize` with `{people: [3, 7], category: "family", subcategory: 12}`. From disk, a
  drop does nothing and the link is not marked as a target.
- Verify: `pnpm --dir web exec vitest run shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest
  -q tests/test_web_server.py` (the script's hash).
- [x] done
## Completion report

- **Outcome:**
  - **Children per box:** `Section.children(box)` gives `Child` entries. The four categories list
    their subcategories two levels deep, by name, each counting its people and its own
    subcategories'. Mail lists its accounts with their conversations.
  - **The sidebar** indents by depth (`depth-0/1/2`). Every identity category and subcategory
    carries `data-category` (and `data-sub`). The counts are gathered once per draw, the same on
    every page. Links keep `@` readable.
  - **The brand** shows the box's span of years.
  - **`shell.js`, served only:** a drop of identities
    (`application/x-caixa-identities`) on a category or subcategory calls `people.categorize`;
    Unassigned sends `category: null`. A `caixa:categorized` event tells the page. From disk,
    nothing is a drop target. `Caixa.rpc` is the shell's way to call the service.
  - **The page works from disk and served:** relative links, and the served policy lists
    `shell.js`'s hash (ticket 6). End to end in both modes is ticket 20.
- **Files:** `caixa/shell/sections.py`, `builtin.py`, `draw.py`, `templates/shell-base.html`,
  `templates/shell.js`; new `tests/test_shell_sidebar.py` (4); `web/tests/shell-script.test.ts`
  (3 new).
- **Errors:** a mail account's link percent-encoded its `@`; `@` is now kept.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_sidebar.py
  tests/test_shell_draw.py tests/test_shell_sections.py tests/test_shell_data.py
  tests/test_web_server.py`: 18 and 28 passed. `pnpm --dir web exec vitest run shell-script`: 7
  passed. mypy: 8 errors, the baseline.
- **Review:** clean. The find box and the work bar join the base page with tickets 18 and 12.

## Notes

Append-only running log. Each entry dated.
