---
id: 20261130-16-identity-page-authoring
title: Identity page authoring
type: feature
priority: medium
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on:
- 20261130-15-the-identity-page
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

Authoring on the identity page when served: rename, merge, names and handles, kind, category.

## Acceptance criteria

- [ ] Served, the identity page renames, merges, edits names and handles, sets the kind and the category.
- [ ] Changes wait for **Update the pages**, as elsewhere.
- [ ] From disk, none of these tools show.

## Context

Requirements: R8. `caixa/service.py` (`people.*`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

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

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
