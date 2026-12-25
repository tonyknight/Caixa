---
id: 20261225-13-every-mode-end-to-end
title: Every mode, end to end
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-04-bringing-in-an-existing-library-whole
- 20261225-05-the-gallery-in-caixa-s-window
- 20261225-06-the-left-bar-the-dashboard-card-and-the-way-back
- 20261225-07-scan-rebuild-and-maps-in-settings
- 20261225-10-a-box-with-only-photos
- 20261225-12-choose-another-face
subtasks: []
---
## Description

The whole way through, from the folder and served, light and dark, by keyboard, and at 50,000 photos.

## Acceptance criteria

- [ ] Index, gallery, person, photo and back, without a broken link, from the folder and served.
- [ ] Light and dark, narrow, keyboard alone, and an accessibility check.
- [ ] At 50,000 photos and 500 people, what photos add to drawing the pages takes seconds.

## Context

Requirements: R7 to R10.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: Every link, from the folder and served

Follow every link and picture from the index: each leads to a file that is there, or, served, is answered; each photo a link names is in the library.

**Files:** `tests/test_photos_links.py`, and what it finds wrong

**Verify:** `pytest -q tests/test_photos_links.py tests/test_photos_served.py`

- [x] done

### T02: The whole way, in each mode

Index, gallery, person, photo and back, by keyboard alone: from the folder and served, light and dark, wide and narrow. Every control has a name; an accessibility check of the pages photos are on.

**Files:** `web/tests/e2e-photos.test.ts`, and what it finds wrong

**Verify:** `pnpm exec vitest run tests/e2e-photos.test.ts`

- [x] done

### T03: At 50,000 photos and 500 people

What photos add to drawing the pages takes seconds, and the index opens as quickly as without faces.

**Files:** `tests/test_photos_many.py` (a scale test: `-m slow`), and what it finds slow

**Verify:** `pytest -q -m slow tests/test_photos_many.py`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
