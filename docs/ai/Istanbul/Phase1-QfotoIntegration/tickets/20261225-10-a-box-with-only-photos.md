---
id: 20261225-10-a-box-with-only-photos
title: A box with only photos
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-09-the-photo-section-and-the-calendar-on-identity
subtasks: []
---
## Description

A box with photos and nothing else has the full index and people's pages.

## Acceptance criteria

- [ ] The index has the dashboard, tiles, left bar, find box and settings that a box with messages has.
- [ ] People's pages are drawn, and followed by renames and merges.
- [ ] A box with only documents or only social posts stays as it is today.

## Context

Requirements: D17.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: The whole box for photos alone

Chattr draws its index and people's pages for an archive without messages when it is asked to; Caixa asks for it where there are photos. Undoing the first import of photos leaves the index as it was, the small one included. A box with only documents or only social posts keeps its small index.

**Files:** `tools/chattr/src/chattr/commands.py`, `tools/chattr/tests/test_extra_people.py`, `caixa/collectors/chattr.py`, `caixa/service.py`, `caixa/undo.py`, `tests/test_photos_only.py`

**Verify:** `pytest -q tests/test_photos_only.py tests/test_photos_in_the_box.py tests/test_photos_undo.py tests/test_undo.py tests/test_social_dashboard.py tests/test_documents_view.py`

- [x] done

### T02: What it looks like, in a browser

The dashboard, tiles, left bar, find box and settings of a box with photos alone, looked at and used.

**Files:** `web/tests/e2e-photos.test.ts`, `tools/chattr/src/chattr/templates/index.html`

**Verify:** `pnpm exec vitest run tests/e2e-photos.test.ts`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
