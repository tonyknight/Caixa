---
id: 20261225-02-the-photos-importer
title: The Photos importer
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-01-qfoto-comes-with-caixa
subtasks: []
---
## Description

An importer beside the others: point at a folder, see what would come in, then copy it (or move it) into `Photos/`.

## Acceptance criteria

- [ ] Preview from qfoto's dry run: how many come in, are there already, are undated; first and last date.
- [ ] Copy is the default; move says what it means and removes an original only once its copy is checked.
- [ ] Progress and cancelling; an interrupted import goes on where it stopped; the Workers setting is used.
- [ ] Street maps follow as the library's setting says; without a network the import still succeeds.
- [ ] It is in Caixa's Import screen.
- [ ] Without exiftool or qfoto it says how to get them, before anything begins.

## Context

Requirements: D3, D4, D7, R1 to R3.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
