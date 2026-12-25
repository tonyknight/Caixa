---
id: 20261225-04-bringing-in-an-existing-library-whole
title: Bringing in an existing library whole
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-03-undo-of-a-photo-import
subtasks: []
---
## Description

Pointed at a folder with a qfoto library, Caixa brings it into the box as it is.

## Acceptance criteria

- [ ] The preview recognizes the library and says what comes with it and how much room it takes.
- [ ] Copy: every file is checked; albums, smart albums, thumbnails, faces and maps are there; no photo is read again by qfoto.
- [ ] Move: an original goes only once its copy is checked, or the folder is renamed on the same disk.
- [ ] A library in use is refused with the reason; interrupted, it goes on where it stopped or leaves the box as it was.
- [ ] A box that has photos takes the library in as a folder of photos, and the preview says that its albums stay behind.

## Context

Requirements: D5, R4.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: qfoto copies a library whole

Files: `tools/qfoto/src/qfoto/copying.py`, `tools/qfoto/src/qfoto/keeping.py`, `tools/qfoto/src/qfoto/commands.py`, `tools/qfoto/docs/Using qfoto from another program.md`, `tools/qfoto/tests/test_copying.py`

`copy_library(source, root, move, dry_run, …)`: every file checked, times kept (so that nothing is read again), the settings
last (with them the library exists), several files at once, goes on where it stopped; a move renames on the same disk, else
deletes each original at the end. `came_in` and `put_back` know of it.

Verify: `cd tools/qfoto && python -m pytest -q tests/test_copying.py tests/test_keeping.py tests/test_documents.py && python -m mypy`

- [x] done

### T02: The importer brings a library in whole

Files: `caixa/collectors/photos.py`, `tests/test_photos_library.py`, `tests/test_photos_undo.py`

Recognized in the preview, with what comes along and the room it takes; whole into a box without photos, as a folder of
photos otherwise.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_photos_library.py tests/test_photos_import.py tests/test_photos_undo.py`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
