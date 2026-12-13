---
id: 20261210-10-box-js-and-react-ui-responsiveness
title: Box JS and React UI responsiveness
type: feature
priority: medium
status: done
created: 2026-12-10
updated: 2026-12-11
closed: 2026-12-11
notes: Done (315 runnable web tests, 25 web server, 981 Chattr green)
parent:
depends_on:
- 20261210-09-web-server-single-read-caching-and-compression
subtasks:
- id: T01
  title: Box JS debounce, NFD caching, rAF marquee rects, O(N) mailItems, and SSE
    progress in index.js/documents-index.js/find.js
  status: done
- id: T02
  title: Windowed MailList.tsx, paginated memoized LeftoversSection.tsx, and caixa/data/web
    rebuild
  status: done
---
## Description

Improve box JS and React UI responsiveness (Requirements R9, R10): debounce filters and eliminate redundant NFD folding, fix marquee `mousemove` layout thrashing, replace 700 ms `jobs.list` polling with SSE in `index.js`, window `MailList.tsx`, paginate `LeftoversSection.tsx` beyond 300 rows, and rebuild `caixa/data/web/`.

## Acceptance criteria

- [x] `index.js`, `documents-index.js`, and `find.js` debounce filter inputs, drop redundant NFD normalization (already folded server-side), and `documents-index.js:apply()` calls `matches()` once per row.
- [x] `index.js` marquee drag caches visible tile rects on `mousedown` and updates via `requestAnimationFrame` instead of per-pixel `getBoundingClientRect()` thrashing; `mailItems()` avoids O(N²) `indexOf` lookups.
- [x] `index.js` subscribes to `/api/caixa/events` SSE instead of 700 ms `jobs.list` polling (with `caixa/web.py` forwarding `pages.pending` events if needed, and `file://` mode unaffected).
- [x] `MailList.tsx` windows rows above 200 items while preserving selection/Shift-click/drag/actions; `LeftoversSection.tsx` supports pagination past 300 rows without re-rendering every row per keystroke.
- [x] `caixa/data/web/` rebuilt cleanly; `pnpm --dir web run check-types`, `pnpm --dir web test`, and `tests/test_web_server.py` pass.

## Context

- Requirements: R9, R10.
- Files: `tools/chattr/src/chattr/templates/{index,find}.js`, `caixa/documents/templates/documents-index.js`, `caixa/web.py`, `web/src/client/mail/MailList.tsx`, `web/src/client/pages/LeftoversSection.tsx`, `caixa/data/web/*`.

## Subtasks

- [x] T01: Box JS debounce, NFD caching, rAF marquee rects, O(N) `mailItems`, and SSE progress in `index.js`/`documents-index.js`/`find.js`
- [x] T02: Windowed `MailList.tsx`, paginated memoized `LeftoversSection.tsx`, and `caixa/data/web/` rebuild

## Implementation plan

Status: done
Current task: T02

### T01: Box JS optimization (`index.js`, `documents-index.js`, `find.js`)
1. `tools/chattr/src/chattr/templates/index.js`: Debounce `filterBox` input (~120 ms, immediate when cleared); cache folded `t._words` and `t._first` on tiles without redundant NFD; cache visible tile rects on marquee `mousedown` + drive selection via `requestAnimationFrame` on `mousemove`; convert `mailItems()` to O(N) `Set`; subscribe to `/api/caixa/events` `EventSource` (`job.progress`, `job.finished`, `pages.pending`) instead of 700 ms `jobs.list` polling when SSE is open (preserving `file://` mode).
2. `caixa/documents/templates/documents-index.js`: Debounce `filter`/`rsText` inputs (~120 ms, immediate when empty); cache `el._words` once per row and invalidate `el._words` alongside `el._author` when `data-identity` updates; fold query terms once in `apply()` and compute `shown` + `counts` in a single pass.
3. `tools/chattr/src/chattr/templates/find.js`: Cache folded row tokens (`row._have`) once per row and debounce `input` (~100 ms, immediate when cleared).

### T02: React UI (`MailList.tsx`, `LeftoversSection.tsx`) & `caixa/data/web/` rebuild
1. `web/src/client/mail/MailList.tsx`: Window `<tbody>` rows when `rows.length > 200` (with overscan + top/bottom spacer rows) while preserving click, Shift-click, `Select all`, `Ctrl/Cmd+A`, `Delete`, drag-and-drop, inline naming, and row tools.
2. `web/src/client/pages/LeftoversSection.tsx` (& `locales.ts` if needed): Paginate beyond `MOST = 300` via `library.proposals` `offset`, isolate each row with `React.memo` + stable callbacks so editing one row's name only re-renders that row, and add tests in `web/tests/leftovers-section.test.tsx`.
3. Rebuild `caixa/data/web/` via `pnpm --dir web run build` and verify `check-types`, `pnpm --dir web test`, `tests/test_web_server.py`, and Chattr pytest.

## Completion report

- **Outcome:** All 5 Acceptance Criteria and T01–T02 subtasks completed and verified (review clean).
- **Files:** `tools/chattr/src/chattr/templates/{index,find}.js`, `caixa/documents/templates/documents-index.js`, `web/src/client/locales.ts`, `web/src/client/mail/MailList.tsx`, `web/src/client/pages/LeftoversSection.tsx`, `caixa/data/web/*`, `web/tests/{box-scripts.test.ts,mail-list.test.tsx,leftovers-section.test.tsx,e2e-categories.test.ts,e2e-documents-rows.test.ts}`.
- **Errors:** None (0 TS errors in `web/src/` and Ticket 10 tests; 42 pre-existing `tsc` errors remain only in older `web/tests/e2e-*.test.ts`, `fake-api.ts`, `render.tsx`, `store.test.ts`; Node v25 requires `NODE_OPTIONS=--no-experimental-webstorage` for jsdom `localStorage.clear()`).
- **Verify:** `pnpm --dir web run build` clean; `pnpm --dir web test` (`315 passed | 105 skipped` across 20 runnable test files, Playwright not installed); `tests/test_web_server.py` (`25 passed`); `(cd tools/chattr && pytest -q)` (`981 passed`).

## Notes

- 2026-12-10: T01 done — 3/3 box-scripts jsdom tests, 25/25 web server tests, and Chattr test suite (979 + 30 CLI/pkg with PATH) passing. Starting T02.
- 2026-12-10: T02 done — 315/315 runnable web tests passing (including `mail-list.test.tsx` windowing >200 rows and `leftovers-section.test.tsx` pagination past 300 rows), `25/25` `test_web_server.py` passing, `981/981` Chattr tests passing. Closing Ticket 10.
