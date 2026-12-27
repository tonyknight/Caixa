---
id: 20261227-04-add-a-photo-of-an-artist-on-the-page
title: Add a photo of an artist on the page
type: feature
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

A photo of one's own has to be put into the right folder by hand today, and a scan run. Agreed with the maintainer on 2026-12-27: with the service, a picture is dropped onto an artist, or chosen from a menu, and is there.

## Acceptance criteria

- [x] A picture file dropped onto an artist's tile, or onto the picture on their page, becomes their photo at once; the menu and a button do the same without a mouse
- [x] It is written where a photo put there by hand belongs, `artist.jpg` in their folder, else `.qaudio/about/<Name>.jpg`, and no look-up ever replaces it
- [x] A photo that is there already is replaced only after a question
- [x] What is no picture, or is too large, is refused with a plain reason, and nothing is changed
- [x] The same for shows

## Context

D26, D29, R7, R16 of the Requirements; Rules, section 15. The service takes requests of the player itself only (`serve.py`).

## Implementation plan

Status: done
Current task: 

### T01: The service keeps a photo

- [x] T01
- **Files:** `changes.py`, `describe.py`, `covers.py`, `tests/test_photos.py`
- **Verify:** `python -m pytest tests/test_photos.py tests/test_serve.py`
- [x] done
### T02: On the page

- [x] T02
- **Files:** `page/photo.js`, `page/views.js`, `page/missing.js`, `page/core.js`, `page/page.css`, `page/*.html`, `tests/browser/photo.test.mjs`
- **Verify:** `node --test tests/browser/photo.test.mjs`
- [x] done
### T03: What is written about it

- [x] T03
- **Files:** `README.md`, `docs/`, the Requirements
- **Verify:** `python -m pytest tests/test_documents.py`, then qaudio's whole suite
- [x] done
## Completion report

- **Outcome:** With the service, a picture file dropped onto an artist or a show, on a tile or on their own page, is their photo at once. A button on the picture and *Photo …* in the menu do the same without a mouse. It is written where one put there by hand would be, and no look-up replaces it. One that is there is replaced only after a question.
- **Files:** `tools/qaudio/src/qaudio/changes.py`, `describe.py`, `covers.py`, `pages.py`, `page/photo.js`, `page/views.js`, `page/missing.js`, `page/core.js`, `page/page.js`, `page/page.css`, `tests/test_photos.py`, `tests/browser/photo.test.mjs`, `tests/browser/access.test.mjs`, the README, the Rules, the Requirements
- **Errors:** None that were left.
- **Verify:** All 634 Python tests of qaudio and all its page tests, 108 in a browser and 71 without one, passed; mypy clean. In a vault of 750 artists and 12,000 songs a photo takes a quarter of a second.

## Review

2026-12-27, in session: clean. In a vault used in place, photos go into `.qaudio/about/` only: nothing is written beside the music.

## Notes

Append-only running log. Each entry dated.
