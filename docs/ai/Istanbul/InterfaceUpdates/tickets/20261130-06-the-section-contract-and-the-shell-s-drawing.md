---
id: 20261130-06-the-section-contract-and-the-shell-s-drawing
title: The section contract and the shell's drawing
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: Section contract, built-ins, draw_shell with record; reset knows it
parent:
depends_on:
- 20261130-01-the-pdfs-on-today-s-index
subtasks: []
plan_status: done
---
## Description

The shell's foundation: the section contract and its registry, drawing with fingerprints, the
record of every file for reset and undo, and `shell.js` among the box's page scripts.

## Acceptance criteria

- [x] A section declares its key, label, group, order, count, dashboard card, page, data, roles and served tools; the built-in sections are registered.
- [x] A stand-in section registered in a test appears in the sidebar, on the dashboard and on its own page.
- [x] Drawing writes only files whose content changed and records them in `.caixa/shell-pages.json`; reset and undo find them.
- [x] `shell.js` is one of the page scripts whose hash the served policy lists.

## Context

Requirements: R2, R14, D1, D4. New `caixa/shell/`; `caixa/web.py` (`PAGE_SCRIPTS`), `caixa/reset.py`, `caixa/undo.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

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
- [x] done
## Completion report

- **Outcome:**
  - **`caixa/shell/sections.py`:** `Card` (a fixed shape: count, line, up to 16 bars, up to three
    names) and `Section` (sidebar group and order, parent, count, card, page with its view,
    draw, data, roles, served tools, planned), with a registry in sidebar order.
  - **`caixa/shell/builtin.py`:** the built-in sections, counted from the master and Chattr's
    database. The owner is not counted. Unrecognized counts unresolved handles, waiting authors,
    and identities sorted as unrecognized. All counts the identities plus the handles and names
    waiting.
  - **`caixa/shell/draw.py`, `draw_shell(box)`:**
    - draws the dashboard (a first form: one fixed-size card per top-level section, dashed when
      planned) and each section's own page, on `shell-base.html` with the sidebar;
    - links are relative, and the current entry carries `aria-current`;
    - it writes only what changed, removes pages no longer wanted (with their emptied folders),
      and records everything in `.caixa/shell-pages.json`;
    - it is not called by imports yet (ticket 19).
  - **`shell.js`** marks a view (`#family`) as current, and is one of the page scripts, so the
    served policy lists its hash.
  - **Reset** removes the recorded pages and the record. The templates ship with the package.
- **Files:** new `caixa/shell/` (`__init__.py`, `sections.py`, `builtin.py`, `draw.py`,
  `templates/shell-base.html`, `index.html`, `section.html`, `shell.js`); `caixa/web.py`,
  `caixa/reset.py`, `pyproject.toml`; new `tests/test_shell_sections.py` (5) and
  `tests/test_shell_draw.py` (5); `tests/test_web_server.py` (the script lists include
  `shell.js`).
- **Errors:** `set_category` takes a list of ids (a test fix); mypy wanted the category counter
  typed; the web server's tests list every page script by name.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_sections.py
  tests/test_shell_draw.py tests/test_documents_view.py tests/test_web_server.py
  tests/test_reset.py`: 46 and 11 passed. mypy: 8 errors, the baseline.
- **Review:** clean. The dashboard and the sidebar are first forms; tickets 9 and 10 complete
  them.

## Notes

Append-only running log. Each entry dated.
