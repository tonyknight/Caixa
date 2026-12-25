---
id: 20261225-07-scan-rebuild-and-maps-in-settings
title: Scan, rebuild and maps in Settings
type: feature
priority: medium
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-02-the-photos-importer
subtasks: []
---
## Description

The library's own maintenance, as jobs of Caixa.

## Acceptance criteria

- [x] Settings has Scan the photos, Rebuild the photo database and Update the maps, each a job with progress and cancelling.
- [x] They are there only when the box has photos, and not in read-only.
- [x] The box's pages follow what a scan found.

## Context

Requirements: D8.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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

- [x] done

## Completion report

- **Outcome:** Settings has a card **Photos** with Scan the photos, Rebuild the photo database and Update the maps, each with a line on when to use it. Each is a job of Caixa's: it says where it is, can be stopped, and uses the Workers setting. Jobs says what a scan found (new, changed, moved, found again, no longer there). After a scan or a rebuild the box's index follows. The box's page counts its photos.
- **Files:** `caixa/photos/upkeep.py` (new), `caixa/service.py`; in the window `PhotosSection.tsx` (new), `SettingsPage.tsx`, `JobsPage.tsx`, `BoxPage.tsx`, `store.ts`, `api.ts`, `locales.ts`; `tests/test_photos_upkeep.py`, `web/tests/photos-section.test.tsx`.
- **Errors:** A step that ended in one go (a small folder) hid the change to the next step, so thumbnails were still called looking; the rule now sees it, for imports as well.
- **Verify:** 6 upkeep and 10 import tests passed; the window's 5 files 88 passed (one found an unused text at first, put right); types: the same older errors, none new.

## Review

2026-12-25. Reviewed T01 and T02 against D8.

- The card is there when the box has photos and can be changed, also when the photo database is broken: that is when a rebuild is needed.
- Update the maps fetches them all again, with what is new; an import fetches only what is missing. Without a network the job fails and says why.
- A rebuild that is stopped leaves the database as it was; tested.

**Verdict: clean.**

## Notes

Append-only running log. Each entry dated.
