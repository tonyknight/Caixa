---
id: 20261130-16-identity-page-authoring
title: Identity page authoring
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: 'Identity page tools: rename, merge into, kind, category, add a name; work
  bar'
parent:
depends_on:
- 20261130-15-the-identity-page
subtasks: []
plan_status: done
---
## Description

Authoring on the identity page when served: rename, merge, names and handles, kind, category.

## Acceptance criteria

- [x] Served, the identity page renames, merges, edits names and handles, sets the kind and the category.
- [x] Changes wait for **Update the pages**, as elsewhere.
- [x] From disk, none of these tools show.

## Context

Requirements: R8. `caixa/service.py` (`people.*`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design:**

- **The manifest** of an identity's page gains its `id` and its other names and handles
  (`names`: `{value, kind, service}`).
- **The page's tools** (`data-served hidden`):
  - Rename;
  - Merge into… (another identity, named);
  - Kind (person, business, organization);
  - Category (Family, Friends, Business, Acquaintances, None);
  - Names and handles: the list, and Add (`people.link`, whose kind comes from what is typed);
  - the work bar.
- **`shell.js`, `Caixa.identityTools(root)`, served only:**
  - each tool calls its method: `people.rename`, `people.merge` (the target found by name through
    `people.list`), `people.kind`, `people.categorize`, `people.link`;
  - after a change, the work bar shows what waits (`pages.pending`), and Update the pages calls
    `people.update`;
  - a group's page has no tools.

### T01: The manifest and the tools' markup

- Files: `caixa/shell/identity_page.py`, `caixa/shell/templates/identity.html`;
  `tests/test_shell_identity_page.py`.
- RED: the manifest has no `id` or `names`; the page has no tools.
- GREEN: Ana's manifest has her id and her email; her page has the tools, hidden until served;
  a group's page has none.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_identity_page.py`, then
  `python -m mypy --python-version 3.12 caixa`.
- [x] done
### T02: The tools at work

- Files: `caixa/shell/templates/shell.js`; `web/tests/shell-script.test.ts`.
- RED: there is no `Caixa.identityTools`.
- GREEN, against the calls made (fetch stood in):
  - Rename, Kind, Category, Merge into (found by name) and Add a name call their methods;
  - the work bar appears, and Update calls `people.update`;
  - from disk, nothing.
- Verify: `pnpm --dir web exec vitest run shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest
  -q tests/test_web_server.py`.
- [x] done
## Completion report

- **Outcome:**
  - **The manifest:** an identity's page carries its `id` and its names and handles.
  - **The tools** (`data-served hidden`): Rename, Merge into…, Kind, Category, Names and handles
    with Add, and the work bar. A group's page has none.
  - **`Caixa.identityTools`** (in `shell.js`, served only, wired once per page) calls
    `people.rename`, `people.merge` (the target found by name through `people.list`),
    `people.kind`, `people.categorize` and `people.link`.
  - **`Caixa.change`** makes a change, then shows the work bar with what waits
    (`pages.pending`); its Update the pages calls `people.update`.
- **Files:** `caixa/shell/identity_page.py`, `templates/identity.html`, `templates/shell.js`;
  `tests/test_shell_identity_page.py` (2 new); `web/tests/shell-script.test.ts` (2 new).
- **Errors:** the tools were wired twice, by the script's own start and by the test; they are
  now wired once per page.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_identity_page.py
  tests/test_web_server.py`: 25 passed. `pnpm --dir web exec vitest run shell-script`: 24 passed.
  mypy: 8 errors, the baseline.
- **Review:** clean.

## Notes

Append-only running log. Each entry dated.
