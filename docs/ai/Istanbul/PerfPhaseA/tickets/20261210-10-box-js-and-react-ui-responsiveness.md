---
id: 20261210-10-box-js-and-react-ui-responsiveness
title: "Box JS and React UI responsiveness"
type: feature
priority: medium
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on:
- 20261210-09-web-server-single-read-caching-and-compression
subtasks: []
---

## Description

Improve box JS and React UI responsiveness (Requirements R9, R10): debounce filters and eliminate redundant NFD folding, fix marquee `mousemove` layout thrashing, replace 700 ms `jobs.list` polling with SSE in `index.js`, window `MailList.tsx`, paginate `LeftoversSection.tsx` beyond 300 rows, and rebuild `caixa/data/web/`.

## Acceptance criteria

- [ ] `index.js`, `documents-index.js`, and `find.js` debounce filter inputs, drop redundant NFD normalization (already folded server-side), and `documents-index.js:apply()` calls `matches()` once per row.
- [ ] `index.js` marquee drag caches visible tile rects on `mousedown` and updates via `requestAnimationFrame` instead of per-pixel `getBoundingClientRect()` thrashing; `mailItems()` avoids O(N²) `indexOf` lookups.
- [ ] `index.js` subscribes to `/api/caixa/events` SSE instead of 700 ms `jobs.list` polling (with `caixa/web.py` forwarding `pages.pending` events if needed, and `file://` mode unaffected).
- [ ] `MailList.tsx` windows rows above 200 items while preserving selection/Shift-click/drag/actions; `LeftoversSection.tsx` supports pagination past 300 rows without re-rendering every row per keystroke.
- [ ] `caixa/data/web/` rebuilt cleanly; `pnpm --dir web run check-types`, `pnpm --dir web test`, and `tests/test_web_server.py` pass.

## Context

- Requirements: R9, R10.
- Files: `tools/chattr/src/chattr/templates/{index,find}.js`, `caixa/documents/templates/documents-index.js`, `caixa/web.py`, `web/src/client/mail/MailList.tsx`, `web/src/client/pages/LeftoversSection.tsx`, `caixa/data/web/*`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
