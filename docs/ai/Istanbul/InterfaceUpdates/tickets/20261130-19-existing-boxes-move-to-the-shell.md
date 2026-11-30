---
id: 20261130-19-existing-boxes-move-to-the-shell
title: Existing boxes move to the shell
type: feature
priority: medium
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on:
- 20261130-10-the-dashboard
- 20261130-11-identities-pages
- 20261130-13-group-texts-and-mail-sections
- 20261130-15-the-identity-page
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

Existing boxes move to the shell on the first redraw after updating, removing only the old files
Caixa recorded, with undo and reset aware of the new ones.

## Acceptance criteria

- [ ] An existing box is redrawn as the shell on its first redraw.
- [ ] Chattr's old index, person and group pages are removed only when Caixa recorded them.
- [ ] Undo and reset know the shell's files.

## Context

Requirements: R14.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

**Design:**

- **Chattr's data mode is on in a box:** the collector passes
  `chattr_lists.data_option(box)` to `publish` and `publish_index`. Chattr then writes the
  conversation pages, the entries pieces and the lists, but no index, person or group pages.
  Chattr's own record (`.caixa/pages.json`) means it removes only the index, person and group
  pages it wrote before (R14).
- **The shell is drawn after every job that draws pages:** import, mail import, undo, refresh,
  documents enrich and reprocess. The service's `_draw_shell` does this, and a failure is a
  warning ("Update the pages draws them"), as the index's was. Corrections and name decisions
  that draw the document pages draw the shell too (`_draw_pages`).
- **What drew the pages** (`box.pages`) becomes one fingerprint of Chattr's templates, the
  shell's and the documents' (`caixa.shell.draw.fingerprint`). An existing box therefore differs
  on its first opening after the update, and is redrawn as the shell. A box with documents and
  no messages is redrawn too.
- **The small documents index and `_index_follows_documents` go:** the shell's dashboard is the
  index.
- **Undo and reset:**
  - undo redraws through the same path, so the shell follows;
  - reset already removes the shell's recorded files (`shell-pages.json`) and their `.data`.
- **Older tests** that read Chattr's index or person pages read the shell's instead.

### T01: Data mode, the shell after every draw, and the fingerprint

- Files: `caixa/collectors/chattr.py`, `caixa/service.py`, `caixa/shell/draw.py`,
  `caixa/documents/pages.py`; new `tests/test_shell_existing_boxes.py`.
- RED: there is no shell after an import; an old fingerprint draws nothing new.
- GREEN:
  - after a WhatsApp import through the service, `index.html` is the shell's, Ana's page is the
    shell's identity page, and Chattr's lists exist;
  - a box marked with an old fingerprint is redrawn on opening;
  - a recorded old Chattr page goes, and a file Caixa never wrote stays;
  - after an undo the dashboard shows the box as it was;
  - a broken shell draw is a warning.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_existing_boxes.py`.
- [x] done
### T02: The older tests read the shell

- Files: the test files that read Chattr's index or person pages (for example
  `test_documents_view.py`, `test_categories.py`, `test_subcategories.py`), and any code they
  show to be wrong.
- RED: they fail with data mode on.
- GREEN: each checks the same behaviour on the shell's pages, or is retired with a reason where
  the shell replaced what it checked.
- Verify: those files, run together (not the full suite).

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
