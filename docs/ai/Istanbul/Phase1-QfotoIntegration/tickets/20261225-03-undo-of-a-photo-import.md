---
id: 20261225-03-undo-of-a-photo-import
title: Undo of a photo import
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

An import of photos is undone like any other: the box is as it was, `Photos/` included.

## Acceptance criteria

- [x] qfoto's database, settings, albums and people file are kept before an import and put back.
- [x] Photos, thumbnails and faces the import brought are gone; what was there before is untouched and the gallery is right.
- [x] The first import undone leaves no `Photos/`.
- [x] An import that moved originals cannot be undone, says so before it begins and in the jobs list.

## Context

Requirements: D6, R5.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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

- [x] done

## Completion report

- **Outcome:** An import of photos is undone like any other. qfoto keeps what its library knows before the import, notes what came in, and puts it back; the photos that came in are deleted and nothing else is. The first import undone leaves no `Photos/`. An import that moved says it cannot be undone: in the option, in the preview and in Jobs.
- **Files:** in qfoto `keeping.py`, three calls in `commands.py` and the guide; in Caixa `undo.py`, `photos/__init__.py`, `service.py`; the window's Jobs page; tests in both.
- **Errors:** Two ways to lose files were found and closed. (1) Undoing any import deleted whatever a person had put into `Photos/` since: `Photos/` is no longer swept. (2) An import that deletes originals, stopped half-way, could be undone, which would have deleted the only copies. The import of organized PDFs had this already; both are now barred before they begin, and allowed again only if no original was deleted.
- **Verify:** qfoto keeping, commands, documents, rebuild 37 passed; undo of photos, undo, organized PDFs 29 passed, and 16 again after the last change; window 41 passed; types as before in all three.

## Review

2026-12-25. Reviewed T01 to T03 against D6, R5 and the acceptance criteria.

- Both failures above were seen in a failing test before the fix.
- What came in is noted right after the import, also when it was stopped or failed, so a later rebuild, move or rename does not matter; a test does all three.
- If what came in cannot be noted, undo is barred, with the reason.
- An undo stopped half-way can be asked for again: the snapshot goes last.
- Minor: albums made after the import go with an undo, as D6 has it; the window says so.

**Verdict: clean.** (one minor, as decided)

## Notes

Append-only running log. Each entry dated.
