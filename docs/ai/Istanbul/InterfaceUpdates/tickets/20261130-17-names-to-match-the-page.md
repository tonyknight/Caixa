---
id: 20261130-17-names-to-match-the-page
title: 'Names to match: the page'
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: ''
parent:
depends_on:
- 20261130-05-found-names-service-and-cli
- 20261130-09-the-base-page-and-the-sidebar
subtasks: []
plan_status: done
---
## Description

The **Names to match** page, served only: pending found names with their best match, and the
decisions, with undo.

## Acceptance criteria

- [x] The page lists pending found names with where they came from, item counts, the best match and why, in tabs by source.
- [x] Match, Another…, New identity (with a kind) and Just a tag work, each with undo.
- [x] It is reached from Needs you and from Caixa ▸ Unrecognized.

## Context

Requirements: R10. Ticket 5's methods.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design:**

- **`People/Names to match.html`** (a section under Caixa ▸ All, after Unrecognized, counting the
  names waiting), with tabs by source: All, PDF authors, Tags in file names.
  - **From disk:** the waiting names as drawn (name, where from, items), and a note that matching
    needs Caixa running.
  - **Served:** `shell.js` (`Caixa.namesToMatch`) asks `identities.names` and draws each name
    with its best match and why, and **Match**, **Another…** (an identity by name, through
    `people.list`), **New identity** (with its kind), **Just a tag**, each calling its method; a
    decided row shows what was done, and **Undo** (`identities.undo`).
- **Needs you's** "Names to match" links to this page.
- The page's file name is to confirm with the maintainer (the naming rule).

### T01: The page, its place in the sidebar, and Needs you's link

- Files: new `caixa/shell/names_page.py`; `caixa/shell/builtin.py`, `caixa/shell/dashboard.py`;
  new `tests/test_shell_names_page.py`.
- RED: there is no page.
- GREEN:
  - the page lists a waiting author with its items;
  - the sidebar has Names to match under All, with its count;
  - the dashboard's Needs you links to the page;
  - the served-only part is marked `data-served hidden`.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_names_page.py tests/test_shell_dashboard.py
  tests/test_shell_sections.py tests/test_shell_sidebar.py`, then `python -m mypy
  --python-version 3.12 caixa`.
- [x] done
### T02: Matching, served

- Files: `caixa/shell/templates/shell.js`; `web/tests/shell-script.test.ts`.
- RED: there is no `Caixa.namesToMatch`.
- GREEN, against the calls made:
  - the rows come from `identities.names`, with the best match and its reason;
  - Match, Another…, New identity (with its kind), Just a tag and Undo call their methods;
  - a tab asks for that source.
- Verify: `pnpm --dir web exec vitest run shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest
  -q tests/test_web_server.py`.
- [x] done
## Completion report

- **Outcome:**
  - **`People/Names to match.html`** (section `names`, beneath Caixa ▸ Unrecognized, counting
    the authors waiting). **Needs you's** "Names to match" links to it.
  - **From disk:** the names waiting, most items first, each with where it came from and how
    many items: every author, and the first 500 tags in file names. Tabs by source filter them.
  - **Served:** `Caixa.namesToMatch` asks `identities.names` and draws each name with its best
    match and why, and **Match**, **Another…** (found by name through `people.list`), **New
    identity** (with a kind: business for an author, otherwise person), **Just a tag**, and
    **Undo** for a decided name. Each goes through `Caixa.change`, so the work bar shows what
    waits to be drawn.
  - **The sidebar** works out each entry's depth from its ancestors, so a section can sit
    beneath a child.
- **Files:** new `caixa/shell/names_page.py`; `caixa/shell/builtin.py`, `dashboard.py`,
  `draw.py`, `templates/shell.js`, `templates/shell-base.html`; new
  `tests/test_shell_names_page.py` (4 tests); `tests/test_shell_sections.py`;
  `web/tests/shell-script.test.ts` (4 new).
- **Errors:**
  - Ticket 16's script test left an unhandled error (its page has no calendar), which makes
    vitest fail the run. The identity page now skips a calendar or entries list it does not
    have.
  - The criterion "reached from Caixa ▸ Unrecognized" was unmet while the page sat under All,
    so it moved beneath Unrecognized.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_*.py tests/test_web_server.py
  tests/test_identities_*.py`: 97 passed (then 50 shell tests after the sidebar move).
  `pnpm --dir web exec vitest run shell-script`: 28 passed, no errors. mypy: 8 errors, the
  baseline.
- **Review:** clean. The page's file name follows R10's name, "Names to match".

## Notes

Append-only running log. Each entry dated.

### 2026-11-30
Done. People/Names to match.html (section 'names' under All, counting waiting authors; Needs you links to it). From disk: the names drawn, tabs filter them. Served: Caixa.namesToMatch with best match, Match/Another…/New identity (kind)/Just a tag/Undo. Also guarded the identity page's calendar and entries against a page without them (an unhandled error in ticket 16's test). Review: clean. The file name follows R10's 'Names to match'.

### 2026-11-30
Names to match now sits beneath Unrecognized in the sidebar (depth from ancestors), so it is reached from Caixa ▸ Unrecognized and from Needs you.
