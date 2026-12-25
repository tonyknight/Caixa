---
id: 20261225-03-undo-of-a-photo-import
title: Undo of a photo import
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

An import of photos is undone like any other: the box is as it was, `Photos/` included.

## Acceptance criteria

- [ ] qfoto's database, settings, albums and people file are kept before an import and put back.
- [ ] Photos, thumbnails and faces the import brought are gone; what was there before is untouched and the gallery is right.
- [ ] The first import undone leaves no `Photos/`.
- [ ] An import that moved originals cannot be undone, says so before it begins and in the jobs list.

## Context

Requirements: D6, R5.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: qfoto keeps what a library knows, and puts it back

Files: `tools/qfoto/src/qfoto/keeping.py`, `tools/qfoto/src/qfoto/commands.py`, `tools/qfoto/docs/Using qfoto from another program.md`, `tools/qfoto/tests/test_keeping.py`

Three promised calls on one folder of the caller's: `keep` (the database, settings, people file, albums, and which files are
there), `came_in` (after an import, however it ended: what it brought), `put_back`. Only what an import brought is deleted.

Verify: `cd tools/qfoto && python -m pytest -q tests/test_keeping.py tests/test_commands.py tests/test_documents.py && python -m mypy`

- [x] done

### T02: Undo of a photo import

Files: `caixa/undo.py`, `caixa/photos/__init__.py`, `caixa/service.py`, `tests/test_photos_undo.py`, `tests/test_documents_named_import.py`

`Photos/` is qfoto's to put back and is never swept by the undo of anything else. An import that deletes originals is
barred from undo before it begins, so that one stopped half-way is too (photos, and the organized PDFs, which had this
hole).

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_photos_undo.py tests/test_undo.py tests/test_documents_named_import.py`

- [x] done

### T03: What the window says before undoing photos

Files: `web/src/client/pages/JobsPage.tsx`, `web/src/client/locales.ts`, `web/tests/jobs-page.test.tsx`, the built window

Verify: `pnpm --dir web exec vitest run tests/jobs-page.test.tsx tests/page.test.tsx`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
