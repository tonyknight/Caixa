---
id: 20261130-19-existing-boxes-move-to-the-shell
title: Existing boxes move to the shell
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: ''
parent:
depends_on:
- 20261130-10-the-dashboard
- 20261130-11-identities-pages
- 20261130-13-group-texts-and-mail-sections
- 20261130-15-the-identity-page
subtasks: []
plan_status: done
---
## Description

Existing boxes move to the shell on the first redraw after updating, removing only the old files
Caixa recorded, with undo and reset aware of the new ones.

## Acceptance criteria

- [x] An existing box is redrawn as the shell on its first redraw.
- [x] Chattr's old index, person and group pages are removed only when Caixa recorded them.
- [x] Undo and reset know the shell's files.

## Context

Requirements: R14.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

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
- [x] done
## Completion report

- **Outcome:**
  - **Chattr's data mode is on in a box:** Chattr writes the conversation pages, the entries
    pieces and the lists; the shell draws the index, the identity pages and the group pages.
    Chattr's own record means it removes only the old pages it wrote; a file Caixa never wrote
    stays.
  - **The shell is drawn wherever pages are drawn:**
    - a collector's `run` leaves the box drawn (Chattr's import and refresh, the PDF import),
      CLI included;
    - the service draws it after document enrich and reprocess, after a refresh of a box with
      documents alone, and after corrections and name decisions;
    - a box created through the service opens on its empty dashboard;
    - a failure is a warning ("Update the pages draws them"), through `caixa.shell.draw.redraw`.
  - **What drew the pages** is one fingerprint of Chattr's, the shell's and the documents'
    templates (`caixa.shell.draw.fingerprint`). An existing box, including one with documents
    alone, is redrawn as the shell on its first opening after the update.
  - **Gone:** the small documents index, `_index_follows_documents`, `shown_count`,
    `chattrs_index` and `box-index.html`. The dashboard is the index.
  - **Fixed on the way:**
    - Chattr's people who are no identity yet (a handle, or an address with a name) get the
      shell's page, so the identities page's links to them land.
    - An identity linked to nothing gets no page: no link, and find sends it to the identities
      page.
    - The owner's removed list hides identities everywhere in the shell.
    - Mail's count, card and accounts come from Chattr's lists, as its pages do.
    - A section whose page is not there (Documents ▸ PDF before the first PDF), and a Needs you
      entry for one, show without a link: no dead links.
    - Recently added lists only imports that added something; the messages sources show as
      Messages.
    - The shell's drawing reports under the `syncing` stage, which the window knows.
  - **Two earlier bugs this surfaced:**
    - Parallel reading (the D15 hot fix) saved answers in the order they arrived, so which of
      two documents took a name, and which took " (2)", varied. `in_parallel(ordered=True)` now
      saves in item order, still with at most `workers` waiting, so stops hold.
    - Two drawings at once (a redraw on opening, and a correction) could both add the same found
      name; the insert is now race-safe (`INSERT OR IGNORE`, then read it back).
- **Files:**
  - `caixa/collectors/chattr.py`, `pdfImport.py`;
  - `caixa/service.py`, `parallel.py`;
  - `caixa/documents/enrich.py`, `pages.py`, `view.py`;
  - `caixa/identities/authors.py`, `tags.py`;
  - `caixa/shell/draw.py`, `builtin.py`, `dashboard.py`, `find.py`, `identities.py`,
    `identity_page.py`, `templates/index.html`, `templates/shell-base.html`;
  - new `tests/test_shell_existing_boxes.py` (6 tests);
  - older tests moved to the shell's pages and data: attachments move, batched pages, Chattr
    collectors, documents people and view, mail filing, pages and sent/received, merge
    anywhere, pages redrawn, remove mail people, service people, subcategories, undo, shell
    dashboard and sidebar; `test_parallel.py` (1 new).
- **Errors:** see "Fixed on the way" and "Two earlier bugs". With data mode on, 35 older tests
  read Chattr's pages; each now checks the same behaviour on the shell's.
- **Verify:** every affected file, 75 of them (the shell's, the documents', the PDF, identity
  and mail files, and every file that read Chattr's pages), run in four parallel groups: all
  pass. `tests/test_documents_reconcile.py` passed twice in a row, `tests/test_documents_enrich.py`
  passed. `pnpm --dir web exec vitest run shell-script`: 30 passed. mypy: 8 errors, the
  baseline. The full suite has not been run (it waits for the end, as asked).
- **Review:** clean. A known cost: every shell page carries the sidebar's counts, so a change
  in a count rewrites every shell page, identity pages included. Written only when changed, but
  at 5,000 identities that is 5,000 writes for one count. Noted for the size checks (R15).

## Notes

Append-only running log. Each entry dated.
