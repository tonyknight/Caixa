---
id: 20261225-06-the-left-bar-the-dashboard-card-and-the-way-back
title: The left bar, the dashboard card and the way back
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-02-the-photos-importer
subtasks: []
---
## Description

From the box's index into the gallery, and back.

## Acceptance criteria

- [ ] Photos is an entry of the left bar on every page that has one, with its count.
- [ ] The dashboard's sources have a photo card: how many, which years, how many people.
- [ ] The gallery leads back to the box, from the folder and served.
- [ ] They appear after the first import and go with its undo.

## Context

Requirements: D12, D13, R7.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
