---
id: 20261130-08-chattr-in-a-box-lists-and-entries-as-data
title: 'Chattr in a box: lists and entries as data'
type: feature
priority: medium
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on:
- 20261130-06-the-section-contract-and-the-shell-s-drawing
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

Chattr in a box hands Caixa its lists and entries as data, and does not draw the index, person or
group pages. On its own, it draws them as today.

## Acceptance criteria

- [ ] With Caixa's option, Chattr writes each person's and group's counts by source, span and handles, and each mail conversation's account, labels, date, subject, person and count, as data.
- [ ] With the option, each person's and group's entries are written per year as `{t, source, html}`, rendered by Chattr's own templates.
- [ ] With the option, no `index.html`, person page or group page is written; conversation and mail pages are unchanged.
- [ ] Without the option, Chattr behaves as today, and its tests pass.

## Context

Requirements: R13, D4. `tools/chattr/src/chattr/pages.py`, `commands.py`; `caixa/collectors/chattr.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

**Design (Chattr, `tools/chattr/src/chattr/pages.py` and `commands.py`):**

- **A data mode,** `render_pages(..., data={"callback": "Caixa.piece", "lists": path})`:
  - the person and group pages are not written;
  - each person's and group's entries are written instead as
    `<its folder>/.data/entries-<year>-<k>.js`, one script per `PER_PIECE` (250) entries, each
    `<callback>({"key": "entries-<year>", "n": k, "of": …, "rows": [{t, source, day, label,
    html}]});`;
  - the `html` is the entry as Chattr's own template draws it: `entry.html`, which `page.html`
    now includes, so the two cannot drift apart;
  - the index is not written. The lists go to `data["lists"]` as JSON: people and groups (title,
    path, counts by source, span, handles, named), mail conversations (account, labels, date,
    title, person, count, path), and each person's and group's years with their pieces;
  - conversation and mail pages are written as today;
  - Chattr never imports Caixa: the loader's name (`callback`) is given to it.
- **Pieces are named by count,** so the lists can name every piece without drawing them (a year's
  entries / 250).
- **Unchanged pages:** a page's pieces are written only when what they hold changed (the same
  fingerprints as pages), and pieces no longer wanted are removed with the pages
  (`_forget_old_pages` also removes recorded files in a `.data` folder).
- **Workers:** a worker's share returns the files it wrote as well as its fingerprints, so the
  data pieces are recorded too.
- **`publish` and `publish_index`** pass `data` on. Without it, Chattr behaves as today.
- **Caixa does not turn it on yet:** that is ticket 19, once the identity page exists.

### T01: Entries as data, and no person, group or index pages

- Files: `tools/chattr/src/chattr/pages.py`, `tools/chattr/src/chattr/templates/page.html`, new
  `tools/chattr/src/chattr/templates/entry.html`; new `tools/chattr/tests/test_render_data.py`.
- RED: `render_pages` has no `data`.
- GREEN:
  - with `data`, no index, person or group page is written, and conversation and mail pages
    are;
  - a person's entries are in `.data/entries-<year>-1.js`, calling the callback, each row with
    its time, source, day and the entry's HTML (its text escaped);
  - a second run writes no piece;
  - without `data`, the pages are as before (Chattr's render tests).
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tools/chattr/tests/test_render_data.py
  tools/chattr/tests/test_render_pages.py tools/chattr/tests/test_render_unchanged.py
  tools/chattr/tests/test_render_mail.py`, then `python -m mypy --python-version 3.12 caixa
  tools/chattr/src`.
- [x] done
### T02: The lists, the workers, and publish

- Files: `tools/chattr/src/chattr/pages.py`, `tools/chattr/src/chattr/commands.py`;
  `tools/chattr/tests/test_render_data.py`.
- RED: with `data`, no lists file is written; with several workers the pieces are not recorded.
- GREEN:
  - the lists file holds the people, groups and mail conversations, and each page's years with
    their pieces, which exist;
  - several workers write the same pieces as one, and all are recorded;
  - `publish(..., data=…)` and `publish_index(..., data=…)` work.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tools/chattr/tests/test_render_data.py
  tools/chattr/tests/test_render_workers.py tools/chattr/tests/test_rebuild.py`, then mypy.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
