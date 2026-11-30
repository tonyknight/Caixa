---
id: 20261130-07-data-files-and-the-loader
title: Data files and the loader
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: Data pieces in .data beside their page; Caixa.load and Caixa.list
parent:
depends_on:
- 20261130-06-the-section-contract-and-the-shell-s-drawing
subtasks: []
plan_status: done
---
## Description

Data files and the loader: lists written as pieces of at most 2 MB in a hidden `.data/` folder
beside their page, loaded by script tag from disk and by fetch when served, and shown in a virtual
list.

## Acceptance criteria

- [x] A list is written as pieces of at most 2 MB, each `Caixa.piece("<key>", <json>);`, in the section's `.data/` folder.
- [x] From `file://` pieces load by script tag; through `caixa serve` by fetch, under the box's current policy.
- [x] A missing or damaged piece is named in the page, and the rest of the page works.
- [x] The virtual list keeps about 500 entries in the page at most.
- [x] The window's file browser does not list `.data/` folders.

## Context

Requirements: R3, D6, D11. `caixa/shell/data.py`, `shell.js`; vitest for the loader and the list.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design:**

- **`caixa/shell/data.py`:**
  - `pieces(key, rows, limit=MAX_PIECE)` splits a list into pieces of at most `limit` bytes (2 MB),
    each the text `Caixa.piece({"key": …, "n": …, "of": …, "rows": […]});`;
  - a row larger than the limit is a piece of its own, never split.
- **`draw_shell`** writes each section's `data(box)` (`{key: rows}`) as
  `<the page's folder>/.data/<key>-<n>.js`:
  - only when changed, recorded with the pages;
  - pieces no longer wanted are removed;
  - before drawing the page, it gives the section `shell.pieces[section][key]`, the pieces' links
    from that page. The page holds them in a `data-pieces` attribute.
- **`shell.js`:**
  - `Caixa.load(key, hrefs) → Promise<rows>`: from `file://` a script tag per piece (each calls
    `Caixa.piece`); served (`http:`), `fetch`, then the JSON between `Caixa.piece(` and `);`. The
    rows come back in piece order;
  - a piece that cannot be loaded or read is named in a notice in the page
    (`.shell-problem`), and the other pieces' rows still come back;
  - `Caixa.list(container, rows, draw, rowHeight)`: a virtual list that keeps only the rows on
    screen (and a margin) in the page, at most 500, redrawn on scroll.
- **The file browser** already leaves out names that begin with a dot (`_listing`); a test
  pins it for `.data`.

### T01: Data written as pieces beside their page

- Files: new `caixa/shell/data.py`; `caixa/shell/draw.py`; `tests/test_shell_data.py` (new).
- RED: there is no `pieces`; a section's data is not written.
- GREEN:
  - a list larger than the limit is split, every piece within it, and the rows put back together
    are the list;
  - a stand-in section's data is written in `Snapshots/.data/`, recorded, and its links reach the
    page;
  - a second draw writes nothing;
  - pieces no longer needed are removed;
  - `browse.list` does not show `.data`.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_data.py tests/test_shell_draw.py`,
  then `python -m mypy --python-version 3.12 caixa`.
- [x] done
### T02: The loader and the virtual list

- Files: `caixa/shell/templates/shell.js`; new `web/tests/shell-script.test.ts` (vitest, jsdom).
- RED: there is no `Caixa.load` or `Caixa.list`.
- GREEN:
  - served, the rows of three pieces come back in order (fetch stood in), and a broken piece is
    named while the others' rows still come;
  - from disk, the rows come through `Caixa.piece` as each script runs (script loading stood in);
  - 10,000 rows keep at most 500 in the page, and scrolling halfway draws the rows there.
- Verify: `pnpm --dir web test -- shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest -q
  tests/test_shell_draw.py tests/test_web_server.py` (the script's hash).
- [x] done
## Completion report

- **Outcome:**
  - **`caixa/shell/data.py`:** `pieces(key, rows)` splits a list into pieces of at most 2 MB, each
    `Caixa.piece({"key", "n", "of", "rows"});`. `</` is escaped, so a piece can never end a
    script. A row larger than the limit is a piece of its own. An empty list is one empty piece.
  - **`draw_shell`** writes each section's data in a hidden `.data/` folder beside its page:
    only when changed, recorded, and removed when no longer wanted. The section's `draw` gets
    `shell.pieces[section][key]`, the links from its page.
  - **`shell.js`:**
    - `Caixa.load(key, hrefs)`: script tags from disk, fetch when served, rows in piece order;
      a piece that cannot be read is named in a `.shell-problem` notice, and the rest still come;
    - `Caixa.list(container, rows, draw, rowHeight)`: at most 500 rows in the page, redrawn on
      scroll.
  - **The file browser** already leaves out dot names; a test pins it for `.data`.
- **Files:** new `caixa/shell/data.py`; `caixa/shell/draw.py`, `caixa/shell/templates/shell.js`,
  `shell-base.html`; new `tests/test_shell_data.py` (4) and `web/tests/shell-script.test.ts` (4).
- **Errors:** none.
- **Verify:** `pnpm --dir web exec vitest run shell-script`: 4 passed.
  `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_data.py tests/test_shell_draw.py
  tests/test_web_server.py`: 28 passed. mypy: 8 errors, the baseline.
- **Review:** clean. Safari from disk (script tags from `file://`) is for the maintainer's
  check; the risk is named in the Requirements.

## Notes

Append-only running log. Each entry dated.
