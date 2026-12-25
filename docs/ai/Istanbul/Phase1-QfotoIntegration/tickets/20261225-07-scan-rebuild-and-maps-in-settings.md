---
id: 20261225-07-scan-rebuild-and-maps-in-settings
title: Scan, rebuild and maps in Settings
type: feature
priority: medium
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-02-the-photos-importer
subtasks: []
---
## Description

The library's own maintenance, as jobs of Caixa.

## Acceptance criteria

- [ ] Settings has Scan the photos, Rebuild the photo database and Update the maps, each a job with progress and cancelling.
- [ ] They are there only when the box has photos, and not in read-only.
- [ ] The box's pages follow what a scan found.

## Context

Requirements: D8.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: Scan, rebuild and maps as jobs

Files: `caixa/photos/upkeep.py`, `caixa/service.py`, `tests/test_photos_upkeep.py`

`photos.scan`, `photos.rebuild` and `photos.maps` each queue a job with progress and cancelling; the box's pages follow
what it found. `box.status` says whether the box has photos, and how many.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_photos_upkeep.py`

- [x] done

### T02: Photos in Settings

Files: `web/src/client/pages/PhotosSection.tsx`, `web/src/client/pages/SettingsPage.tsx`, `web/src/client/pages/JobsPage.tsx`, `web/src/client/pages/BoxPage.tsx`, `web/src/client/api.ts`, `web/src/client/store.ts`, `web/src/client/locales.ts`, `web/tests/photos-section.test.tsx`

A card with the three, there only when the box has photos and can be changed; Jobs says what each did.

Verify: `pnpm --dir web exec vitest run tests/photos-section.test.tsx tests/settings-page.test.tsx tests/jobs-page.test.tsx tests/box-page.test.tsx tests/page.test.tsx`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
