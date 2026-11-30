---
id: 20261130-06-the-section-contract-and-the-shell-s-drawing
title: The section contract and the shell's drawing
type: feature
priority: medium
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on:
- 20261130-01-the-pdfs-on-today-s-index
subtasks: []
plan_status: in-progress
current_task: T03
---
## Description

The shell's foundation: the section contract and its registry, drawing with fingerprints, the
record of every file for reset and undo, and `shell.js` among the box's page scripts.

## Acceptance criteria

- [ ] A section declares its key, label, group, order, count, dashboard card, page, data, roles and served tools; the built-in sections are registered.
- [ ] A stand-in section registered in a test appears in the sidebar, on the dashboard and on its own page.
- [ ] Drawing writes only files whose content changed and records them in `.caixa/shell-pages.json`; reset and undo find them.
- [ ] `shell.js` is one of the page scripts whose hash the served policy lists.

## Context

Requirements: R2, R14, D1, D4. New `caixa/shell/`; `caixa/web.py` (`PAGE_SCRIPTS`), `caixa/reset.py`, `caixa/undo.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T03

**Design (new package `caixa/shell/`):**

- **`sections.py`:**
  - `Card(count, line, spark, top)`: the dashboard card's fixed shape. `spark` is up to 16
    numbers, and `top` up to three names. Nothing else can make a card grow.
  - `Section`: `key`, `label`, `group` (`caixa`, `identities` or `collections`), `order`,
    `page` (a path in the box, with an optional `#view`), `count(box)`, and optional members:
    - `card(box)`;
    - `draw(box, shell)`, which returns the page's content, or `None` when another part of Caixa
      draws that page (for example `PDF.html` until ticket 14);
    - `data(box)`, the lists written as data (ticket 7);
    - `roles` and `served` (the service methods its page uses when served);
    - `parent` (its place under another entry) and `planned` (a source not imported yet: a dashed
      card).
  - `register(section)`, `sections()` (the registry, in sidebar order), `unregister(key)`, for
    tests.
- **`builtin.py`:** the built-in sections, registered on import, with counts from the master
  and Chattr's database:
  - Caixa: All, with Unrecognized and Unassigned under it;
  - Identities: Family, Friends, Business and Acquaintances;
  - Collections: Group Texts, Mail, and Documents with PDF under it;
  - planned: Photos, Video, Audio and Notes.

  The identities' pages are views of `People/People.html` (D12).
- **`draw.py`, `draw_shell(box) -> Drawn`:**
  - the shell's facts are gathered once: each section's count, and the sidebar;
  - it draws `index.html` (the dashboard; a first form here, which ticket 10 completes) and the
    page of each section that draws its own, on one base page with the sidebar (ticket 9 completes
    it);
  - links are relative;
  - only files whose text changed are written (through `.part`);
  - pages no longer wanted are removed;
  - every file is recorded in `.caixa/shell-pages.json`.

  It is not called by imports yet: until existing boxes move to the shell (ticket 19), it is drawn
  only when asked.
- **`templates/`** (`base.html`, `index.html`, `section.html`, `shell.js`), on Chattr's base, as
  the document pages are. `shell.js` begins `/* The box's shell:`, and joins `web.PAGE_SCRIPTS`
  (folder `shell`), so the served policy lists its hash.
- **Reset** knows the record (`STATE` and `_written_files`). Undo restores the databases and
  redraws; the record removes what is no longer wanted.

### T01: The section contract and the built-in sections

- Files: new `caixa/shell/__init__.py`, `caixa/shell/sections.py`, `caixa/shell/builtin.py`; new
  `tests/test_shell_sections.py`.
- RED: there is no `caixa.shell`.
- GREEN:
  - the built-ins are registered in sidebar order, with their groups and parents;
  - their counts follow a box: identities by category, Unassigned, PDFs, mail conversations;
  - a planned section counts 0 and is marked planned;
  - a stand-in section registers and unregisters.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_sections.py`, then `python -m
  mypy --python-version 3.12 caixa`.
- [x] done
### T02: Drawing the shell

- Files: new `caixa/shell/draw.py` and `caixa/shell/templates/`; `caixa/web.py`
  (`PAGE_SCRIPTS`); new `tests/test_shell_draw.py`.
- RED: there is no `draw_shell`.
- GREEN:
  - a stand-in section appears in the sidebar of `index.html` and of its own page, with its count,
    and its card is on the dashboard;
  - its page holds its content;
  - a second draw writes nothing;
  - a section taken away has its page removed;
  - the record lists every file;
  - `shell.js` is in `PAGE_SCRIPTS`, and its hash in `box_csp()`.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_draw.py
  tests/test_shell_sections.py tests/test_documents_view.py`, then mypy.
- [x] done
### T03: Reset knows the shell's pages

- Files: `caixa/reset.py`; `tests/test_shell_draw.py`.
- RED: after `draw_shell`, a reset leaves the stand-in's page.
- GREEN: reset removes every recorded page, and the record.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_draw.py tests/test_reset.py`,
  then mypy.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
