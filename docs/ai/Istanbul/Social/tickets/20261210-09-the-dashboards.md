---
id: 20261210-09-the-dashboards
title: The dashboards
type: feature
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on:
- 20261210-08-the-left-bar-s-social-section
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

The dashboards (R8, D15): a card and a timeline colour for each platform on the box's Dashboard
(Chattr's overview takes more than one extra source), and each platform's own dashboard page.

## Acceptance criteria

- [ ] The box's Dashboard shows a Facebook and an Instagram card (count, short line, sparkline, identities tagged most) and their colours in the timeline; the PDF card is unchanged; no card for a platform not imported.
- [ ] `Social/Facebook/Facebook.html` and `Social/Instagram/Instagram.html`: totals, posts across the years, albums with covers, people tagged most, friends or followers matched and waiting; the left bar beside them.
- [ ] Each page opens from disk and served without a script error; screenshots looked at (R14).

## Context

R8, D15. `tools/chattr/src/chattr/pages.py` (`_overview`, `_extra_source`), `caixa/dashboard.py`, `caixa/documents/view.py` and its templates (a Caixa page with the left bar), `caixa/web.py` (`PAGE_SCRIPTS`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

### T01: More than one source of the program's own on Chattr's Dashboard
Files: `tools/chattr/src/chattr/pages.py` (`overview["sources"]`: a list of sources beside `documents`, each with its name, slug, items, files, bytes, months, line and an optional link; each is a row in the All view's table, a part of every total, a card (a link when it has one), a colour in the one timeline and its legend), `tools/chattr/src/chattr/templates/index.html` (the cards that link; Facebook's and Instagram's colours), `tools/chattr/tests/test_render_pages.py`.
Verify: `cd tools/chattr && python -m pytest -q tests/test_render_pages.py && cd ../.. && PYTHONUNBUFFERED=1 python -m pytest -q tests/test_dashboard.py`
- [x] done

### T02: Facebook and Instagram on the box's Dashboard
Files: `caixa/social/dashboard.py` (new: each platform imported as a source: its items (posts, pictures, videos), files and bytes on disk, items by month, first and last day, a line ("7 posts · 13 pictures · 2 videos"), its dashboard's link), `caixa/dashboard.py` (`overview["sources"]`), `tests/test_social_dashboard.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_dashboard.py tests/test_dashboard.py`
- [ ] done

### T03: Each platform's dashboard page
Files: `caixa/social/pages.py` (new: `draw_social`: each platform's dashboard, `Social/<Platform>/<Platform>.html`, with the left bar: totals (posts, pictures, videos, albums, friends or followers, years), posts across the years, the albums with their covers, the people tagged most, friends or followers matched and waiting, links to Posts, Photos, Videos; pages it drew before and no longer draws are removed; a box with no conversations gets the small index, leading to its documents and its social pages), `caixa/social/templates/social.html` and `platform.html` (new), `caixa/social/templates/social.js` (new: the left bar's folds and sections, kept as the index keeps them), `caixa/web.py` (`PAGE_SCRIPTS`: `social.js`), `caixa/documents/pages.py` and `caixa/documents/templates/box-index.html` (the small index lists what it leads to), `caixa/collectors/social.py` (draws the pages after an import), `caixa/collectors/chattr.py` (the social pages are drawn again with the document pages, so their left bar stays the index's), `tests/test_social_dashboard.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_dashboard.py tests/test_dashboard.py tests/test_documents_view.py tests/test_web_server.py && cd web && pnpm exec vitest run tests/e2e-pages.test.ts tests/e2e-documents.test.ts`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
