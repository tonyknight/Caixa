---
id: 20261225-10-a-box-with-only-photos
title: A box with only photos
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-09-the-photo-section-and-the-calendar-on-identity
subtasks: []
---
## Description

A box with photos and nothing else has the full index and people's pages.

## Acceptance criteria

- [x] The index has the dashboard, tiles, left bar, find box and settings that a box with messages has.
- [x] People's pages are drawn, and followed by renames and merges.
- [x] A box with only documents or only social posts stays as it is today.

## Context

Requirements: D17.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The whole box for photos alone

Chattr draws its index and people's pages for an archive without messages when it is asked to; Caixa asks for it where there are photos. Undoing the first import of photos leaves the index as it was, the small one included. A box with only documents or only social posts keeps its small index.

**Files:** `tools/chattr/src/chattr/commands.py`, `tools/chattr/tests/test_extra_people.py`, `caixa/collectors/chattr.py`, `caixa/service.py`, `caixa/undo.py`, `tests/test_photos_only.py`

**Verify:** `pytest -q tests/test_photos_only.py tests/test_photos_in_the_box.py tests/test_photos_undo.py tests/test_undo.py tests/test_social_dashboard.py tests/test_documents_view.py`

- [x] done

### T02: What it looks like, in a browser

The dashboard, tiles, left bar, find box and settings of a box with photos alone, looked at and used.

**Files:** `web/tests/e2e-photos.test.ts`, `tools/chattr/src/chattr/templates/index.html`

**Verify:** `pnpm exec vitest run tests/e2e-photos.test.ts`

- [x] done

## Completion report

- **Outcome:** Photos alone make a whole box: the dashboard, the tiles, the left bar with the categories, the find box, Names to match, and a page for everyone in the photos. Renames, merges and categories work there as in any box. Messages or documents imported later join what is there. A box with only documents, or only social posts, keeps its small index; photos give it the whole one, and undoing them gives the small one back.
- **Files:** `caixa/collectors/chattr.py`, `caixa/service.py`, `caixa/undo.py`; Chattr's `commands.py` (`publish(even_empty=True)`); `tests/test_photos_only.py`, `tests/test_photos_people.py`, `tests/test_photos_upkeep.py`, `tools/chattr/tests/test_extra_people.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** Undoing the first import that draws the whole index, over a box that had the small one, left the whole index behind, leading to pages that were gone. It was so before photos too, for messages imported after documents; both are put right.
- **Verify:** 5 tests of a box of photos alone passed, and 79 beside them (the box's pages, undo, reset, documents, social, upkeep, people); Chattr 70; 6 in a browser; types: the same older errors, none new.

## Review

2026-12-25. Reviewed T01 and T02 against D17 and R5.

- Two older tests expected the small index and no page for a person at the first import of photos: they now expect what this ticket makes.
- The find box finds people, not single photos; the gallery's own search does that.

**Verdict: clean.**

## Notes

Append-only running log. Each entry dated.
