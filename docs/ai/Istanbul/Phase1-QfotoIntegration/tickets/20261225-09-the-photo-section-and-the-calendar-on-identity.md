---
id: 20261225-09-the-photo-section-and-the-calendar-on-identity
title: The photo section and the calendar on identity pages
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

A person's page shows the photos they are in.

## Acceptance criteria

- [x] The latest photos as thumbnails, and a link to all of them in the gallery; each opens by its lasting link; no picture is copied.
- [x] The calendar and the list of days have one entry for each day, leading to that day's photos of them in the gallery.
- [x] The tile's and the page's counts and dates include photos.
- [x] The page is drawn quickly for someone in thousands of photos.

## Context

Requirements: D14, D15, R7, R8.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: qfoto says on which days someone is in the photos

`commands.appearances(root, latest=12)`: for everyone in the photos, each day with how many photos and videos and a link to them in the gallery, and their latest photos; `Photo.small`, the 400-pixel thumbnail.

**Files:** `tools/qfoto/src/qfoto/commands.py`, its guide, `tools/qfoto/tests/test_commands.py`

**Verify:** `(cd tools/qfoto; pytest -q tests/test_commands.py)`

- [x] done

### T02: Pictures on a person's page

A group of links a program gives a person's page may have pictures (thumbnails that lead elsewhere), one link to all of them, and entries that stand for several items. The section follows the page's filters. A tile's sources can be told apart. A page's dates include every entry.

**Files:** `tools/chattr/src/chattr/pages.py`, `tools/chattr/src/chattr/templates/page.html`, `person.js`, `tools/chattr/tests/test_extra_people.py`

**Verify:** `(cd tools/chattr; pytest -q tests/test_extra_people.py tests/test_render_pages.py tests/test_render_unchanged.py)`

- [x] done

### T03: Their photos on their page

An identity's page has their latest photos, a link to all of them, and one entry for each day; their tile counts them. Someone who is only in the photos has a page and a tile, the owner too. After an import, a scan or a rebuild the pages are drawn.

**Files:** `caixa/photos/people.py`, `caixa/documents/people.py`, `caixa/service.py`, `tests/test_photos_pages.py`, `web/tests/e2e-photos.test.ts`

**Verify:** `pytest -q tests/test_photos_pages.py tests/test_photos_people.py tests/test_extra_people.py tests/test_documents_people.py` and `pnpm exec vitest run tests/e2e-photos.test.ts`

- [x] done

## Completion report

- **Outcome:** A person's page shows their latest 12 photos, as qfoto's own thumbnails, with a link to all of them in the gallery; each opens the photo there. Every day they were photographed is one entry of the page ("2 photos and 1 video"), which leads to that day's photos of them; photos without a date stand under No date. Counts, years, sources and the calendar include the photos, on the page and on the tile, and the page's filters act on them. Someone who is only in the photos has a page and a tile, the owner too. Pages are drawn at the end of an import, a scan and a rebuild.
- **Files:** `caixa/photos/people.py` (`on_pages`), `caixa/documents/people.py`, `caixa/dashboard.py`, `caixa/service.py`; Chattr's `pages.py`, `page.html`, `person.js`, `tiles.html`, `base.html`; qfoto's `commands.py` and its guide (`appearances`, `Photo.small`, new promises); `tests/test_photos_pages.py`, `tests/fixtures/tagged_photos.py`, `tools/chattr/tests/test_extra_people.py`, `tools/qfoto/tests/test_commands.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** A page's dates named only its messages, not its documents; they now cover every entry, photos included.
- **Verify:** 6 tests of the pages, 77 Chattr, 14 qfoto, 53 and 45 beside them passed; 5 in a browser; 15,120 photos and 5,040 videos over 5,040 days drawn within the test's 15 seconds; with 50,000 photos of 300 people qfoto answers in 0.4 s; types: the same older errors, none new.

## Review

2026-12-25. Reviewed T01 to T03 against D14, D15, R7 and R8.

- After an import of photos the pages of people are drawn at once, not when **Update the pages** is pressed: the new tiles would lead to pages that are not there yet. Changes to people that were waiting are drawn with them.
- The page and the tile count from one list, so they agree.
- The thumbnails are linked where the library keeps them: a box that is copied whole keeps them, and nothing is there twice.
- A box with photos and no messages still has the small index and no people's pages: ticket 10.

**Verdict: clean.**

## Notes

Append-only running log. Each entry dated.
