---
id: 20261130-18-find-and-search
title: Find and search
type: feature
priority: medium
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on:
- 20261130-07-data-files-and-the-loader
- 20261130-09-the-base-page-and-the-sidebar
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

Find and search: from disk, a find index of names, aliases, titles and tags; served, the same box
also searches inside documents.

## Acceptance criteria

- [ ] From disk, find returns identities, documents and tags by name, loading only the pieces for the letters typed.
- [ ] Served, the find box also searches inside documents (full text and meaning) and shows results by section.

## Context

Requirements: R11. `caixa/documents/search.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

**Design:**

- **The find index** is the data of a hidden section, `find` (`caixa/shell/find.py`), written at
  the box's root (`.data/`). It has one list per first letter, `find-<letter>`: `a`–`z`, `0` for
  digits, `_` for anything else. A row goes under the first letter of each word of its name and
  its other names. Each row is `{n, k, h, s, a}`:
  - `n` the name or title;
  - `k` its kind: identity, group, document, tag;
  - `h` its link from the box's root;
  - `s` a line under it;
  - `a` its other names.

  The rows are the box's identities (not the owner), Chattr's groups, the documents (title, year,
  author, tags) and the document tags. A small manifest, `.data/find-1.js` (key `find`), names
  each letter's pieces.
- **The find box** is in the base page's sidebar, so it is on every shell page and every document
  page. It is `hidden` until the script shows it (with scripts off it would do nothing), and it
  carries `data-home`, the page's link to `index.html`, so links from the root resolve.
- **`Caixa.find`** loads the manifest, then only the pieces for the first letter typed. Every word
  typed must begin a word of the name or of its other names. Results are grouped by section:
  Identities, Group Texts, Documents, Tags.
  - **Served:** it also asks `documents.search` (full text and meaning). Its hits are a last group,
    "Inside documents", each with its page and snippet, linking to the file at `#page=N`.

### T01: The find index

- Files: new `caixa/shell/find.py`; `caixa/shell/builtin.py`; new `tests/test_shell_find.py`;
  `tests/test_shell_sections.py`.
- RED: there is no find index.
- GREEN:
  - the manifest names a piece per letter;
  - "Ana Costa" is under `a` and `c`, with her page;
  - a document's title and a tag are found;
  - the owner is not;
  - the pieces go with a reset.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_find.py tests/test_shell_sections.py
  tests/test_shell_draw.py`.
- [x] done
### T02: The find box

- Files: `caixa/shell/templates/shell-base.html`, `shell.js`, `caixa/shell/draw.py`;
  `tests/test_shell_find.py`; `web/tests/shell-script.test.ts`.
- RED: there is no find box.
- GREEN:
  - the box is on the dashboard, a section page and a document page, with the right `data-home`;
  - `Caixa.find` loads only the letter's pieces, matches word beginnings and aliases, and groups
    the results by section;
  - served, it adds "Inside documents" from `documents.search`, and a later answer replaces an
    earlier one.
- Verify: `pnpm --dir web exec vitest run shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest
  -q tests/test_shell_find.py tests/test_shell_documents.py tests/test_web_server.py`, then mypy.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
