---
id: 20261225-11-faces-in-place-of-initials
title: Faces in place of initials
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-08-names-in-photos-become-identities
subtasks: []
---
## Description

Where a person's initials are shown, their face is shown if there is one.

## Acceptance criteria

- [x] Tiles, the left bar, pages, and lists of people show the largest face; without one, the initials as today.
- [x] Pictures load as they come into view; the index opens as quickly as without.
- [x] A face that is gone shows the initials, not a broken picture.
- [x] Names are read aloud; light and dark both look right.

## Context

Requirements: D16, R8, R9.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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

- [x] done

## Completion report

- **Outcome:** Wherever a person's initials are drawn, their largest face stands over them: the tiles, the left bar of their page, the Friends and Followers pages, and the documents' page by people. The pictures are qfoto's own, linked where the library keeps them. They load as they come into view: the dashboard asks for none. Someone without a face, and one whose picture is gone, shows the initials as before.
- **Files:** `caixa/photos/people.py` (`faces`), `caixa/dashboard.py`, `caixa/social/pages.py`, `person.html`, `social.js`, `caixa/documents/pages.py`, `view.py`, `documents.html`, `documents-index.js`; Chattr's `pages.py`, `tiles.html`, `tiles.css`, `page.html`, `index.js`, `person.js`; `tests/test_photos_faces.py`, `tests/fixtures/tagged_photos.py`, `tools/chattr/tests/test_extra_people.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** A picture that was gone showed the browser's mark for a broken one beside the initials; it is now taken away.
- **Verify:** 4 tests of faces, 72 Chattr, and those of the pages beside them passed; 7 in a browser, light and dark; types: the same older errors, none new.

## Review

2026-12-25. Reviewed T01 to T03 against D16, R8 and R9.

- The name is read aloud from the tile; the picture says nothing of its own.
- A face needs a nested tag that ends in the person's name, as in qfoto: without one, no picture is cut, and the initials stay.
- After a merge or a rename the documents' and friends' pages take the face at the next drawing, as they take the name.

**Verdict: clean.**

## Notes

Append-only running log. Each entry dated.
