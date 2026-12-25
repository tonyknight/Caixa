---
id: 20261225-02-the-photos-importer
title: The Photos importer
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-01-qfoto-comes-with-caixa
subtasks: []
---
## Description

An importer beside the others: point at a folder, see what would come in, then copy it (or move it) into `Photos/`.

## Acceptance criteria

- [x] Preview from qfoto's dry run: how many come in, are there already, are undated; first and last date.
- [x] Copy is the default; move says what it means and removes an original only once its copy is checked.
- [x] Progress and cancelling; an interrupted import goes on where it stopped; the Workers setting is used.
- [x] Street maps follow as the library's setting says; without a network the import still succeeds.
- [x] It is in Caixa's Import screen.
- [x] Without exiftool or qfoto it says how to get them, before anything begins.

## Context

Requirements: D3, D4, D7, R1 to R3.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: qfoto says what a library holds, and when a photo was taken

Files: `tools/qfoto/src/qfoto/commands.py`, `tools/qfoto/src/qfoto/intake.py`, `tools/qfoto/docs/Using qfoto from another program.md`, `tools/qfoto/tests/test_commands.py`

`commands.about(root)`: how many photos and videos, undated, first and last date, people, albums, smart albums, and
whether street maps are wanted. `Outcome.taken`: the date of a photo, for what a dry run says.

Verify: `cd tools/qfoto && python -m pytest -q tests/test_commands.py tests/test_documents.py tests/test_intake.py && python -m mypy`

- [x] done

### T02: The Photos importer

Files: `caixa/collectors/photos.py`, `caixa/collectors/registry.py`, `pyproject.toml`, `tests/conftest.py`, `tests/test_photos_import.py`

Preview, copy or move, progress, cancelling, workers, maps, and what is said when exiftool or qfoto is missing.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_photos_import.py tests/test_collector_contract.py tests/test_cli.py`

- [x] done

### T03: The import screen's words

Files: `web/src/client/pages/ImportPage.tsx`, `web/src/client/components/Progress.tsx`, `web/src/client/locales.ts`, `web/tests/import-page.test.tsx`, the built window

Photos are not an export of conversations: the preview, the steps and the report say photos.

Verify: `pnpm --dir web exec vitest run tests/import-page.test.tsx tests/progress.test.tsx && pnpm --dir web check-types`

- [x] done

## Completion report

- **Outcome:** Photos are an importer like the others: a folder is looked at (qfoto's dry run), then copied or moved into `Photos/` by date, with progress, a Stop that leaves the library whole, the box's Workers setting, and street maps after. The Import screen speaks of photos and folders, not of exports and conversations, in both languages.
- **Files:** `caixa/collectors/photos.py`, `registry.py`, `pyproject.toml`, `README.md`; in qfoto `commands.about`, `Outcome.taken`, and exiftool is looked for before a library is made; the window (`ImportPage.tsx`, `Progress.tsx`, `locales.ts`); tests.
- **Errors:** `pnpm check-types` does not pass: 42 errors, all in the window's test files, the same 42 as before this ticket (compared with the commit before it); none in `web/src`. Left as they are.
- **Verify:** photos import 10 passed; importer contract and command line 52 passed; qfoto's commands, documents and intake 90 passed, commands and command line again after the last change 24 passed; window 60 passed; mypy: Caixa 41 older errors, none new; qfoto none. Not tried with real photos or real maps (the tests have no network).

## Review

2026-12-25. Reviewed T01 to T03 against D3, D4, D7, R1 to R3 and the acceptance criteria.

- Caixa calls only `qfoto.commands`; both additions are in qfoto's guide and have tests there.
- A preview writes nothing, and an import without exiftool or qfoto leaves no `Photos/` behind.
- Moving: a test compares every original that is gone with the copies in the box.
- Minor: a Stop during the maps ends the import as cancelled although all the photos are in. What that means for undo is ticket 03's.

**Verdict: clean.** (one minor, taken up in ticket 03)

## Notes

Append-only running log. Each entry dated.
