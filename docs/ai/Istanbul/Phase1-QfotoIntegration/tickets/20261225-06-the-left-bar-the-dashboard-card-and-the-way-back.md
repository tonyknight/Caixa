---
id: 20261225-06-the-left-bar-the-dashboard-card-and-the-way-back
title: The left bar, the dashboard card and the way back
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-02-the-photos-importer
subtasks: []
---
## Description

From the box's index into the gallery, and back.

## Acceptance criteria

- [x] Photos is an entry of the left bar on every page that has one, with its count.
- [x] The dashboard's sources have a photo card: how many, which years, how many people.
- [x] The gallery leads back to the box, from the folder and served.
- [x] They appear after the first import and go with its undo.

## Context

Requirements: D12, D13, R7.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: What a dashboard needs to know of a library

Files: `tools/qfoto/src/qfoto/commands.py`, `tools/qfoto/docs/Using qfoto from another program.md`, `tools/qfoto/tests/test_commands.py`

`about` says how much room the photos take, how many are of each month, and what the gallery's page is called.
`read_people` gives back what `write_people` wrote.

Verify: `cd tools/qfoto && python -m pytest -q tests/test_commands.py tests/test_documents.py && python -m mypy`

- [x] done

### T02: Photos in the left bar and on the dashboard

Files: `caixa/photos/__init__.py`, `caixa/dashboard.py`, `caixa/documents/view.py`, `caixa/documents/templates/box-index.html`, `caixa/service.py`, `tools/chattr/src/chattr/templates/sidebar.html`, `tools/chattr/src/chattr/templates/index.html`, `tests/test_photos_in_the_box.py`

An entry beside Group Texts and Mail, a source of the dashboard, both drawn again after an import and an undo, and the
gallery's way back to the box.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_photos_in_the_box.py tests/test_dashboard.py tests/test_social_sidebar.py tests/test_social_dashboard.py tests/test_photos_undo.py`

- [x] done

## Completion report

- **Outcome:** The left bar has an entry **Photos** with its count, beside Group Texts and Mail, on every page that carries the bar. The dashboard has a photo card (how many, which years, how many people, how many videos), and photos are in its timeline and its table of sources. The gallery leads back to the box by its name. All of it comes with the first import and goes with its undo.
- **Files:** `caixa/photos/pages.py` (new), `caixa/dashboard.py`, `caixa/documents/view.py`, `caixa/documents/pages.py`' small index, `caixa/service.py`; Chattr's `sidebar.html`, `sidebar.css`, `index.html`; qfoto's `about` (`bytes`, `months`, `page`) and `read_people`; `tests/test_photos_in_the_box.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** The entry was first drawn further left than its neighbours; seen on a picture of the page and put right.
- **Verify:** Caixa 30 passed, Chattr's pages 54 passed, qfoto 21 passed; in a browser 3 passed, with the way back and forth; types as before.

## Review

2026-12-25. Reviewed T01 and T02 against D12, D13 and R7.

- The entry has no section of its own: Chattr's bar takes a group without a name, and other boxes' pages are the same as before.
- Without qfoto the entry stays and says no number, as the gallery opens all the same.
- Only the way back is written into the people file here; who is who stays as it was. Ticket 08 writes the people.

**Verdict: clean.**

## Notes

Append-only running log. Each entry dated.
