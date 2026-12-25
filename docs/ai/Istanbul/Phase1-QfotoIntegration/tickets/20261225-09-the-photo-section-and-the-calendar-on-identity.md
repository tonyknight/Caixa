---
id: 20261225-09-the-photo-section-and-the-calendar-on-identity
title: The photo section and the calendar on identity pages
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

A person's page shows the photos they are in.

## Acceptance criteria

- [ ] The latest photos as thumbnails, and a link to all of them in the gallery; each opens by its lasting link; no picture is copied.
- [ ] The calendar and the list of days have one entry for each day, leading to that day's photos of them in the gallery.
- [ ] The tile's and the page's counts and dates include photos.
- [ ] The page is drawn quickly for someone in thousands of photos.

## Context

Requirements: D14, D15, R7, R8.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: qfoto says on which days someone is in the photos

`commands.appearances(root, latest=12)`: for everyone in the photos, each day with how many photos and videos and a link to them in the gallery, and their latest photos; `Photo.small`, the 400-pixel thumbnail.

**Files:** `tools/qfoto/src/qfoto/commands.py`, its guide, `tools/qfoto/tests/test_commands.py`

**Verify:** `(cd tools/qfoto; pytest -q tests/test_commands.py)`

- [x] done

### T02: Pictures on a person's page

A group of links a program gives a person's page may have pictures (thumbnails that lead elsewhere), one link to all of them, and entries that stand for several items. The section follows the page's filters. A tile's sources can be told apart. A page's dates include every entry.

**Files:** `tools/chattr/src/chattr/pages.py`, `tools/chattr/src/chattr/templates/page.html`, `person.js`, `tools/chattr/tests/test_extra_people.py`

**Verify:** `(cd tools/chattr; pytest -q tests/test_extra_people.py tests/test_render_pages.py tests/test_render_unchanged.py)`

- [ ] done

### T03: Their photos on their page

An identity's page has their latest photos, a link to all of them, and one entry for each day; their tile counts them. Someone who is only in the photos has a page and a tile, the owner too. After an import, a scan or a rebuild the pages are drawn.

**Files:** `caixa/photos/people.py`, `caixa/documents/people.py`, `caixa/service.py`, `tests/test_photos_pages.py`, `web/tests/e2e-photos.test.ts`

**Verify:** `pytest -q tests/test_photos_pages.py tests/test_photos_people.py tests/test_extra_people.py tests/test_documents_people.py` and `pnpm exec vitest run tests/e2e-photos.test.ts`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
