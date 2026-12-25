---
id: 20261225-08-names-in-photos-become-identities
title: Names in photos become identities
type: feature
priority: high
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

Everyone tagged in the photos is an identity of the box, and the gallery uses the box's names.

## Acceptance criteria

- [ ] A name that is an identity's, or one of its other names, is matched by itself, the owner's included; any other becomes an identity.
- [ ] A new identity whose name is close to another's is listed in Names to match, with a merge in one click.
- [ ] Its category comes from the nested tag when a level is a category's name; a category the owner chose is kept.
- [ ] Merged, renamed, deleted or set aside: it holds at the next import, and the gallery follows.
- [ ] The people file is written after every import and every change to people.

## Context

Requirements: D9 to D12, R6.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: qfoto says which nested tags name a person

`Someone.tags`: the nested tags whose last level is one of the person's names, the one on most photos first.

**Files:** `tools/qfoto/src/qfoto/commands.py`, its guide, `tools/qfoto/tests/test_commands.py`

**Verify:** `(cd tools/qfoto; pytest -q tests/test_commands.py)`

- [x] done

### T02: Names in photos become identities

`found_names.source` gains `photo_person` (migration 12). New `caixa/photos/people.py`: `take(box)` gives each name in the photos an identity: the one with that name or among whose names it is (the owner too; a name two identities share is neither's), else a new one, in the category its nested tag names. A decision made earlier holds: matched, merged, renamed, kept as a tag; and nobody on the removed list comes back. A library brought in whole with a people file of its own keeps what that file knew. `write(box)` writes the library's people file: one name for each identity that is in the photos, its other names, its page once there is one, and the way back.

**Files:** `caixa/schema.py`, `caixa/photos/people.py`, `caixa/photos/pages.py`, `tests/test_photos_people.py`

**Verify:** `pytest -q tests/test_photos_people.py tests/test_identities_schema.py`

- [x] done

### T03: It happens at each import and each change to people

After an import, scan or rebuild of photos, after any other import, after each change to people, and once pages are drawn (their addresses). A change to people never fails because of the photos.

**Files:** `caixa/service.py`, `caixa/owner.py` if needed, `tests/test_photos_people.py`

**Verify:** `pytest -q tests/test_photos_people.py tests/test_photos_import.py tests/test_photos_upkeep.py tests/test_service_people.py`

- [x] done

### T04: Close names in Names to match

A new identity that is only in the photos, and whose name is close to another's, is listed: Match merges it in one click, Keep apart leaves both; either is final, and Undo takes it back. With how many photos, and a link to them. The counts (left bar, Needs you) include it.

**Files:** `caixa/identities/names.py`, `caixa/dashboard.py`, `caixa/service.py`, `tools/chattr/src/chattr/templates/index.js`, `tests/test_photos_names.py`, `web/tests/e2e-photos.test.ts`

**Verify:** `pytest -q tests/test_photos_names.py tests/test_identities_names.py tests/test_names_match_sure.py` and `pnpm exec vitest run tests/e2e-photos.test.ts`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
