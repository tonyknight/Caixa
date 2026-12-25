---
id: 20261225-11-faces-in-place-of-initials
title: Faces in place of initials
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-08-names-in-photos-become-identities
subtasks: []
---
## Description

Where a person's initials are shown, their face is shown if there is one.

## Acceptance criteria

- [ ] Tiles, the left bar, pages, and lists of people show the largest face; without one, the initials as today.
- [ ] Pictures load as they come into view; the index opens as quickly as without.
- [ ] A face that is gone shows the initials, not a broken picture.
- [ ] Names are read aloud; light and dark both look right.

## Context

Requirements: D16, R8, R9.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: Chattr shows a face where a program gives one

`overview["faces"]`: `{name: address}`. The tile and the person's page show it over the initials, so that one that is gone, or has not loaded yet, leaves the initials.

**Files:** `tools/chattr/src/chattr/pages.py`, `tools/chattr/src/chattr/templates/tiles.html`, `tiles.css`, `page.html`, `tools/chattr/tests/test_extra_people.py`

**Verify:** `(cd tools/chattr; pytest -q tests/test_extra_people.py tests/test_render_pages.py)`

- [x] done

### T02: Faces from the photos

Each identity's largest face, on the tiles and pages, on the Friends and Followers pages, and on the documents' page.

**Files:** `caixa/photos/people.py`, `caixa/dashboard.py`, `caixa/social/pages.py`, `caixa/social/templates/person.html`, `caixa/documents/pages.py`, `caixa/documents/view.py`, `caixa/documents/templates/documents.html`, `documents-index.js`, `tests/test_photos_faces.py`

**Verify:** `pytest -q tests/test_photos_faces.py tests/test_photos_pages.py tests/test_social_people.py tests/test_documents_view.py`

- [x] done

### T03: Faces in a browser

They load as they come into view and not with the dashboard; one that is gone shows the initials; light and dark.

**Files:** `web/tests/e2e-photos.test.ts`

**Verify:** `pnpm exec vitest run tests/e2e-photos.test.ts`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
