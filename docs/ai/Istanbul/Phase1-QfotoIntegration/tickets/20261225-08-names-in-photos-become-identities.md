---
id: 20261225-08-names-in-photos-become-identities
title: Names in photos become identities
type: feature
priority: high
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

Everyone tagged in the photos is an identity of the box, and the gallery uses the box's names.

## Acceptance criteria

- [x] A name that is an identity's, or one of its other names, is matched by itself, the owner's included; any other becomes an identity.
- [x] A new identity whose name is close to another's is listed in Names to match, with a merge in one click.
- [x] Its category comes from the nested tag when a level is a category's name; a category the owner chose is kept.
- [x] Merged, renamed, deleted or set aside: it holds at the next import, and the gallery follows.
- [x] The people file is written after every import and every change to people.

## Context

Requirements: D9 to D12, R6.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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

- [x] done

## Completion report

- **Outcome:** Everyone tagged in the photos is an identity of the box. A name the box knows, by the identity's name or another of its names, is matched, the owner's too; any other becomes an identity, in the category its nested tag names. A new one whose name is close to another's waits in Names to match under **People in photos**, with how many photos and a link to them: **Merge into …** joins the two in one click, **Keep apart** leaves both, and either can be undone. Decisions hold at the next import and after a reset; nobody who was removed comes back. The gallery shows the box's names, and leads to a person's page once there is one.
- **Files:** `caixa/photos/people.py` (new), `caixa/identities/names.py`, `caixa/schema.py` (version 12), `caixa/service.py`, `caixa/dashboard.py`, `caixa/cli.py`, `caixa/reset.py`; `SettingsPage.tsx`, `locales.ts`; Chattr's `index.html` and `index.js`; qfoto's `commands.py` and its guide (`Someone.tags`, a new promise); `tests/test_photos_people.py`, `tests/test_photos_names.py`, `tests/fixtures/tagged_photos.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** The first rule for close names asked again about "Ana Silva" after "Ana" had been answered; a name the owner has settled no longer counts as close to anything.
- **Verify:** 7 tests of close names, 14 of people, and those of names, dashboard and PDF names passed; qfoto's commands 13; Chattr's pages 54; in a browser 4 (photos) and 6 (names); types: the same older errors, none new.

## Review

2026-12-25. Reviewed T01 to T04 against D9 to D12.

- **For the owner to know:** the people file holds the identities that are in the photos, not every identity of the box, so a photo library taken elsewhere does not carry an address book.
- A name that two identities share is neither's: it becomes an identity of its own and is asked about, never guessed.
- Two identities the photos call by one name cannot both be told to qfoto (a name in the photos is one person's); the second is then shown as the photos have it.
- A change to people is made at once also while an import of photos runs; the gallery takes it up when that ends.
- A reset leaves the photos, and its texts now say so. A misspelt name that is corrected in the photos leaves no identity behind, unless it had been sorted.
- 500 names in the photos against 5,000 identities are compared in well under 1.5 s.

**Verdict: clean.**

## Notes

Append-only running log. Each entry dated.
