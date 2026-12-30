---
id: 20261230-16-obsidian-in-the-window
title: Obsidian in the window
type: feature
priority: medium
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-09-update-from-a-repository
subtasks: []
plan_status: done
---
## Description

**The window:** the import screen, the card in Settings, *Update* (R12; D36, D37).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] A vault can be brought in through the import screen: what it is, what is asked, what would come, the progress in its own words, and what came
- [x] Settings has a card *Obsidian* with each vault, its notes, when it was brought up to date, and to which commit of which branch
- [x] *Update* brings a vault in again from where it came, and says so when that folder is not there; *Draw again* draws the reader from the box alone
- [x] The box's own page in the window lists the vaults; the Jobs page and the notices say in words what a job with notes did, and what undoing one means
- [x] The reset says that the vaults go with everything imported
- [x] The notes are drawn again by themselves when Caixa draws them otherwise than before: when the box is opened in the window, and with *Update the pages*
- [x] A box that is only read shows no card and changes nothing
- [x] All words are there in both languages

## Implementation plan

Status: done
Current task: 

The service says what the box has (`box.status`), and gets `obsidian.update`. The window gets one card and the words of the import. Where a list of kinds stands in the window's code, *obsidian* joins it.

### T01: What the box has, *Update*, and notes drawn by an older Caixa

Files: `caixa/obsidian/importing.py`, `caixa/obsidian/reader.py`, `caixa/service.py`, `tests/test_obsidian_upkeep.py` (new), `tests/test_worker_protocol.py`

`held`, `behind`, `obsidian.update`; the job that redraws pages draws the notes too when they are behind.

Verify: `python -m pytest -q tests/test_obsidian_upkeep.py tests/test_worker_protocol.py`

- [x] done

### T02: The window

Files: `web/src/client/pages/ObsidianSection.tsx` (new), `SettingsPage.tsx`, `ImportPage.tsx`, `BoxPage.tsx`, `JobsPage.tsx`, `Progress.tsx`, `Toasts.tsx`, `store.ts`, `api.ts`, `locales.ts`, `web/tests/obsidian-section.test.tsx` (new), `import-page.test.tsx`, `jobs-page.test.tsx`, `box-page.test.tsx`, `page.test.tsx`

The card, and the words wherever audio and video have theirs.

Verify: `pnpm --dir web exec vitest run tests/obsidian-section.test.tsx tests/import-page.test.tsx tests/jobs-page.test.tsx tests/box-page.test.tsx tests/page.test.tsx`

- [x] done

### T03: All of it in a real browser

Files: `web/tests/e2e-obsidian-window.test.ts` (new)

From the import screen to the reader, a commit, *Update*, and the note as it is now.

Verify: `pnpm --dir web exec vitest run tests/e2e-obsidian-window.test.ts`

- [x] done

## Completion report

- **Outcome:** A vault comes in through the import screen, in words of its own. Settings has the card *Obsidian*: each vault with its notes, when it was brought up to date, to which commit of which branch, and from where; *Update* for each, and *Draw again* for all. *Update* says so when the folder is not there, and what to do. The window's page of the box, the Jobs page, the notices, undoing and the reset speak of notes too, in both languages. The notes are drawn again by themselves when this Caixa draws them otherwise than the one before: when the box is opened in the window, and with the next drawing of the pages.
- **Files:** `web/src/client/pages/ObsidianSection.tsx` (new), `SettingsPage.tsx`, `ImportPage.tsx`, `BoxPage.tsx`, `JobsPage.tsx`, `components/Progress.tsx`, `Toasts.tsx`, `store.ts`, `api.ts`, `locales.ts`, the built `caixa/data/web`; `caixa/service.py` (`obsidian.update`, `box.status`, drawing what is behind), `caixa/obsidian/importing.py` (`held`, `behind`), `caixa/obsidian/reader.py`; `tests/test_obsidian_upkeep.py`, `web/tests/obsidian-section.test.tsx`, `web/tests/e2e-obsidian-window.test.ts` (new), `tests/test_worker_protocol.py`, `web/tests/{import,jobs,box}-page.test.tsx`, `page.test.tsx`
- **Errors:** None that stayed: a missing import, found by the first run of the tests.
- **Verify:** Vaults looked after, protocol and reset 57 passed; import, undo, identities, first page 61; serving and identities' methods 56; the window's unit tests 365; the way through the window in a real browser 1 passed (import, a commit, *Update*, *Draw again*, the folder moved away); mypy 41 as before; black clean.

### Review

2026-12-30: Clean. Screenshots of the import screen and of the card were looked at.

## Notes

Append-only running log. Each entry dated.
