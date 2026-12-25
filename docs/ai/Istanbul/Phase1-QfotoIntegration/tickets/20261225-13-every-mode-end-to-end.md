---
id: 20261225-13-every-mode-end-to-end
title: Every mode, end to end
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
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

- [x] Index, gallery, person, photo and back, without a broken link, from the folder and served.
- [x] Light and dark, narrow, keyboard alone, and an accessibility check.
- [x] At 50,000 photos and 500 people, what photos add to drawing the pages takes seconds.

## Context

Requirements: R7 to R10.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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

- [x] done

## Completion report

- **Outcome:** Every link of a box with photos leads somewhere, from the folder, served, and served read-only. The way from the index to the gallery, a person, a photo and back goes by keyboard alone, light and dark, wide and narrow. At 50,000 photos of 500 people, drawing everything takes about 9 seconds the first time and 6 after that, and faces add about 10 ms to opening the index.
- **Files:** `tests/test_photos_links.py`, `tests/test_photos_many.py`, `tests/fixtures/served_box.py`, `tests/test_photos_served.py`, `web/tests/e2e-photos.test.ts`; Chattr's `index.html`, `page.html`, `person.js`.
- **Errors:** Four older ones, on pages photos are now on, all fixed. In a narrow window the index was more than three times as wide as the window, and a person's page kept its two columns, with a sliver left for what is on it. On a person's page the initials took the grey of the text beside them. A month without anything was a button without a name.
- **Verify:** 4 tests of links and 9 of the served gallery, 72 Chattr, the scale test (`-m slow`) and 13 in a browser passed; types: the same older errors, none new.

## Review

2026-12-25. Reviewed T01 to T03 against R7 to R10.

- An accessibility check (axe) of the gallery found nothing. On the box's older pages it finds two colours a little under the usual contrast: white on Nord's blue (4.0 to 1, where 4.5 is asked) and the orange counts in the dark (4.2). They are the box's look, so they are left for the maintainer to decide.
- The speeds are of this development container (4 cores), with made-up photos.
- Checked in Chromium only.

**Verdict: clean.**

## Notes

Append-only running log. Each entry dated.
