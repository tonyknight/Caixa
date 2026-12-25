---
id: 20261225-12-choose-another-face
title: Choose another face
type: feature
priority: medium
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-11-faces-in-place-of-initials
subtasks: []
---
## Description

The owner picks the face that stands for someone.

## Acceptance criteria

- [ ] With Caixa running, Choose another on a person's page shows their faces, or initials instead.
- [ ] The choice is kept by the photo's lasting mark and survives a scan, a rebuild and a merge.
- [ ] Not offered from the folder or in read-only.

## Context

Requirements: D16, R10.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: qfoto tells all the faces of someone

`people(root, faces=12)`: how many faces of each, `None` for all; `Face.mark`, the first 16 characters of its photo's fingerprint, and `Face.name`, the name it has there.

**Files:** `tools/qfoto/src/qfoto/commands.py`, its guide, `tools/qfoto/tests/test_commands.py`

**Verify:** `(cd tools/qfoto; pytest -q tests/test_commands.py)`

- [x] done

### T02: The choice, kept

Table `faces` (version 13); `photos.faces` lists someone's faces, `photos.face.choose` keeps one of them, the initials, or the largest again. It is by the photo's mark, so it holds after a scan and a rebuild, goes with a merge, and is in the owner's file, so it holds after a reset.

**Files:** `caixa/schema.py`, `caixa/master.py`, `caixa/owner.py`, `caixa/photos/people.py`, `caixa/service.py`, `tests/test_photos_faces.py`

**Verify:** `pytest -q tests/test_photos_faces.py tests/test_identities_schema.py tests/test_owner.py tests/test_reset.py`

- [ ] done

### T03: Choose another, on the page

A tool beside Rename and Merge on a person's page, with Caixa running and the box not read-only.

**Files:** `tools/chattr/src/chattr/templates/person.js`, `page.html`, `web/tests/e2e-photos.test.ts`

**Verify:** `pnpm exec vitest run tests/e2e-photos.test.ts`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
