---
id: 20261225-04-bringing-in-an-existing-library-whole
title: Bringing in an existing library whole
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-03-undo-of-a-photo-import
subtasks: []
---
## Description

Pointed at a folder with a qfoto library, Caixa brings it into the box as it is.

## Acceptance criteria

- [x] The preview recognizes the library and says what comes with it and how much room it takes.
- [x] Copy: every file is checked; albums, smart albums, thumbnails, faces and maps are there; no photo is read again by qfoto.
- [x] Move: an original goes only once its copy is checked, or the folder is renamed on the same disk.
- [x] A library in use is refused with the reason; interrupted, it goes on where it stopped or leaves the box as it was.
- [x] A box that has photos takes the library in as a folder of photos, and the preview says that its albums stay behind.

## Context

Requirements: D5, R4.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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

- [x] done

## Completion report

- **Outcome:** Pointed at a folder with a qfoto library, and with no photos in the box yet, Caixa brings it in as it is: photos, albums, smart albums, thumbnails, faces and maps, every file checked, none read again. The preview says what comes along and the room it takes. A move renames the folder on the same disk, or deletes each original after its copy was checked. In a box that has photos it is taken in as a folder of photos, and the preview says that its albums stay behind.
- **Files:** in qfoto `copying.py` (new), `keeping.py`, `library.py`, `commands.py` and the guide; in Caixa `collectors/photos.py`, `photos/__init__.py`; tests in both.
- **Errors:** The first version compared originals with their copies after the gallery had been drawn anew, and so left `index.html` behind in a move; what was checked is now noted before. Hidden files outside `.qfoto` are not copied (qfoto looks at none), so a move to another disk leaves them where they were; the guide's text says "hidden files" nowhere else, the module does.
- **Verify:** qfoto copying, keeping, documents 24 passed; photos library, import and undo 25 passed; types as before in both.

## Review

2026-12-25. Reviewed T01 and T02 against D5, R4 and the acceptance criteria.

- The settings are copied last, so a copy that was stopped is never taken for a library; another folder cannot come into it by mistake, and the message says how to go on.
- That nothing is read again is tested on the rows themselves: the moment each photo was read is the source's.
- The source is held by qfoto's own lock while it is copied; one in use is refused in the preview already.
- Undo takes a whole library out again, also one that was stopped, and leaves what a person put there since.
- Minor: a move of a library stopped before anything was deleted is barred from undo all the same. Running it again goes on.

**Verdict: clean.** (one minor, on the safe side)

## Notes

Append-only running log. Each entry dated.
