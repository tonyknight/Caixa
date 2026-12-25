---
id: 20261225-12-choose-another-face
title: Choose another face
type: feature
priority: medium
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-11-faces-in-place-of-initials
subtasks: []
---
## Description

The owner picks the face that stands for someone.

## Acceptance criteria

- [x] With Caixa running, Choose another on a person's page shows their faces, or initials instead.
- [x] The choice is kept by the photo's lasting mark and survives a scan, a rebuild and a merge.
- [x] Not offered from the folder or in read-only.

## Context

Requirements: D16, R10.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: qfoto tells all the faces of someone

`people(root, faces=12)`: how many faces of each, `None` for all; `Face.mark`, the first 16 characters of its photo's fingerprint, and `Face.name`, the name it has there.

**Files:** `tools/qfoto/src/qfoto/commands.py`, its guide, `tools/qfoto/tests/test_commands.py`

**Verify:** `(cd tools/qfoto; pytest -q tests/test_commands.py)`

- [x] done

### T02: The choice, kept

Table `faces` (version 13); `photos.faces` lists someone's faces, `photos.face.choose` keeps one of them, the initials, or the largest again. It is by the photo's mark, so it holds after a scan and a rebuild, goes with a merge, and is in the owner's file, so it holds after a reset.

**Files:** `caixa/schema.py`, `caixa/master.py`, `caixa/owner.py`, `caixa/photos/people.py`, `caixa/service.py`, `tests/test_photos_faces.py`

**Verify:** `pytest -q tests/test_photos_faces.py tests/test_identities_schema.py tests/test_owner.py tests/test_reset.py`

- [x] done

### T03: Choose another, on the page

A tool beside Rename and Merge on a person's page, with Caixa running and the box not read-only.

**Files:** `tools/chattr/src/chattr/templates/person.js`, `page.html`, `web/tests/e2e-photos.test.ts`

**Verify:** `pnpm exec vitest run tests/e2e-photos.test.ts`

- [x] done

## Completion report

- **Outcome:** With Caixa running, a person's page has **Choose another face**: all their faces, the largest first, 48 at a time, with **Largest face** and **Initials instead** above them. The face changes on that page at once, and everywhere else with **Update the pages**. The choice is kept by the photo's lasting mark and the name it has there, so it holds when the photo is renamed or moved, scanned, or the photo database is made again; it goes with a rename and a merge (whoever stays keeps their own choice), and outlives a reset, unless the names are to be forgotten too. A chosen face that is gone gives way to the largest until it is back.
- **Files:** `caixa/schema.py` (version 13, `faces`), `caixa/master.py`, `caixa/owner.py`, `caixa/photos/people.py`, `caixa/service.py` (`photos.faces`, `photos.face.choose`); Chattr's `person.js`, `page.html`; qfoto's `commands.py` and its guide (`people(faces=)`, `Face.mark`, `Face.name`, new promises); `tests/test_photos_faces.py`, `tests/test_owner.py`, `tools/qfoto/tests/test_commands.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** None that outlived their task.
- **Verify:** 8 tests of faces, 49 of the box's database, owner's file and reset, 72 Chattr and 14 qfoto passed; 8 in a browser, the new one by keyboard; types: the same older errors, none new.

## Review

2026-12-25. Reviewed T01 to T03 against D16 and R10.

- The tool is not there when the pages are opened from the folder or the box is read-only, and Caixa refuses the change then, whoever asks.
- Someone without a cut face is told what one needs: a face marked with their name, and a nested tag that ends in it.
- Beyond the plan: the choice is also in the owner's file (`.caixa/owner.json`), like categories, so a reset does not lose it.

**Verdict: clean.**

## Notes

Append-only running log. Each entry dated.
