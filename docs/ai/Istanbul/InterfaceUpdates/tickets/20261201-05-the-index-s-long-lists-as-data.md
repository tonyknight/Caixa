---
id: 20261201-05-the-index-s-long-lists-as-data
title: The index's long lists as data
type: feature
priority: medium
status: done
plan_status: done
created: 2026-12-01
updated: 2026-12-02
closed: 2026-12-02
notes: ''
parent:
depends_on:
- 20261201-04-the-filter-sort-and-letter-rail
subtasks: []
current_task: T04
---
## Description

Keep `index.html` small at any size (R3, D6, D11): the identity tiles, the groups and the mail list are
written as data pieces beside the index and loaded by the page; each view's first screen stays in
the HTML; only what is on screen is drawn. Nothing looks or behaves differently.

## Acceptance criteria

- [x] Pieces of at most 2 MB, each `Caixa.piece({...});`, in a hidden `.data/` folder beside `index.html`, written only when changed.
- [x] From disk they load by script tag; served, by fetch, under the box's current policy (`web.PAGE_SCRIPTS` unchanged in spirit).
- [x] Each view's first screen is in the HTML; with scripts off, it and every link work.
- [x] At most about 500 tiles are in the page; 5,000 scroll smoothly; selection, drag, merge and naming work across the whole list.
- [x] `index.html` stays under 300 KB on a synthetic box with 5,000 identities and 20,000 mail conversations.
- [x] A missing piece is named on the page; the rest works.
- [x] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - All before and after, side by side (should look the same)
  - the synthetic 5,000-identity box scrolled to the middle
  - Mail before and after
  - scripts off: All's first screen

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R3, R15, D6, D11, D14. Reuse the withdrawn writer `caixa/shell/data.py` (`pieces`) and the loader and
virtual list (`Caixa.piece`, `Caixa.load`, `Caixa.list`) in `caixa/shell/templates/shell.js` at
`5f2c6f5` (the last commit with the withdrawn shell; `git show 5f2c6f5:<path>`), moved into Chattr (it draws the index). Chattr: `pages.py` (`render_index`), `index.js`.
Safari loading from disk is checked by the maintainer at this gate.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

Design: a list short enough (`INLINE_LIMIT`, 250) stays whole in the page, as today. A longer one keeps its first `FIRST_SCREEN` rows (60; mail 100) in the HTML and the rest goes to `.data/<list>-<n>.js` pieces of at most 2 MB, each row the HTML of its tile (one markup, from `tiles.html`, for the page and the pieces). The page's script loads the pieces (script tags from disk, fetch when served), makes every row an element held in memory, and attaches only the rows near the screen (never more than about 500), so the selection, the range, merge and naming work on the whole list while the page holds a window of it.

### T01: The server side: tile markup shared, data pieces, first screen and a note for no-script
Files: `tools/chattr/src/chattr/templates/tiles.html` (new macros: person tile, group tile, mail item), `index.html`, `tools/chattr/src/chattr/datapieces.py` (new: `pieces`, `write_pieces`, only when changed, stale ones removed), `pages.py` (`_index`, `FIRST_SCREEN`, `INLINE_LIMIT`, `CHATTR_INLINE_LIMIT`), `tools/chattr/tests/test_data_pieces.py` (new)
Verify: `cd tools/chattr && python -m pytest -q tests`
- [x] done

### T02: The page: loader, windowed lists, and the guards while the rest is loading
Files: `tools/chattr/src/chattr/templates/index.js` (`load`, `wrap`, `windowed`, mail rows, `complete`), `index.html` (styles for the windows), `caixa/web.py` (nothing expected: the pieces are fetched as text)
Verify: `cd tools/chattr && python -m pytest -q tests && cd ../../web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-sort-mail.test.ts tests/e2e-clean-mail.test.ts`
- [x] done

### T03: A big box: from disk, from a static server and from Caixa; the size and the scroll
Files: `tools/chattr/tests/bigbox.py` (new: synthetic identities and mail), `web/tests/e2e-big.test.ts` (new), `tests/test_dashboard.py` if Caixa's own overview needs a line
Verify: `cd web && pnpm exec vitest run tests/e2e-big.test.ts`
- [x] done

### T04: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22)
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-sort-mail.test.ts tests/e2e-clean-mail.test.ts`
- [x] done

## Completion report

- **Outcome:** The index's long lists (people, groups, mail) keep their first screen in index.html and the rest in hidden .data/*.js pieces, loaded by script tag from disk and by fetch when served; only the rows near the screen are on the page.
- **Files:** tools/chattr datapieces.py, pages.py, templates (tiles.html, index.html, index.js); caixa/reset.py; tests (test_data_pieces, e2e-big, bigbox.py).
- **Errors:** Big mail rows and heading were first drawn differently from the old list and fixed after comparing before/after; the sidebar's mail counts gained thousands separators. e2e 'merges by dropping one person onto another' cannot run in forced-window mode (it drops onto a tile not in the current view).
- **Verify:** Chattr 933 passed; relevant Caixa files 155 passed; browser 34 passed.
- **UI review gate:** Approved by the maintainer, 2026-12-02.

## Notes

Append-only running log. Each entry dated.

### 2026-12-01
T01 and T02 done: pieces beside the index (first 60 rows in the page, the rest in .data/*.js of at most 2 MB, written only when changed), loaded by script tag from disk and by fetch when served; every row an element held in memory; a wall attaches only the rows near the screen (never more than about 20 rows around it). 5,000 identities and 20,000 mail conversations: index.html 191 KB. All existing browser tests also pass when forced onto the pieces and windows with CHATTR_INLINE_LIMIT=3 CHATTR_FIRST_SCREEN=2 CHATTR_WINDOW=4, but 'merges by dropping one person onto another' (it drops onto a tile that is not in the current view: its tiles are not in the page then, as they should not be).

### 2026-12-01
Gate T04: screenshots published as an artifact (https://claude.ai/artifact/Qk3KfFX32sXZkBVVB2KaKX): All, Mail and scripts-off before/after, a 4,875-identity box in the middle, the rail, 20,000 mail, 975 selected across the list. Found and fixed while comparing: big mail lists put the account heading inside the card and were 3 px tighter per row (now matched to under a pixel); the sidebar's mail counts had no thousands separator. Waiting for the maintainer's approval (Safari from disk to be checked by the maintainer).

### 2026-12-02
Maintainer approved the gate (2026-12-02). Done.
