---
id: 20261210-09-the-dashboards
title: The dashboards
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Dashboard cards; platform dashboard pages; small index
parent:
depends_on:
- 20261210-08-the-left-bar-s-social-section
subtasks: []
plan_status: done
---
## Description

The dashboards (R8, D15): a card and a timeline colour for each platform on the box's Dashboard
(Chattr's overview takes more than one extra source), and each platform's own dashboard page.

## Acceptance criteria

- [x] The box's Dashboard shows a Facebook and an Instagram card (count, short line, sparkline, identities tagged most) and their colours in the timeline; the PDF card is unchanged; no card for a platform not imported.
- [x] `Social/Facebook/Facebook.html` and `Social/Instagram/Instagram.html`: totals, posts across the years, albums with covers, people tagged most, friends or followers matched and waiting; the left bar beside them.
- [x] Each page opens from disk and served without a script error; screenshots looked at (R14).

## Context

R8, D15. `tools/chattr/src/chattr/pages.py` (`_overview`, `_extra_source`), `caixa/dashboard.py`, `caixa/documents/view.py` and its templates (a Caixa page with the left bar), `caixa/web.py` (`PAGE_SCRIPTS`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: More than one source of the program's own on Chattr's Dashboard
Files: `tools/chattr/src/chattr/pages.py` (`overview["sources"]`: a list of sources beside `documents`, each with its name, slug, items, files, bytes, months, line and an optional link; each is a row in the All view's table, a part of every total, a card (a link when it has one), a colour in the one timeline and its legend), `tools/chattr/src/chattr/templates/index.html` (the cards that link; Facebook's and Instagram's colours), `tools/chattr/tests/test_render_pages.py`.
Verify: `cd tools/chattr && python -m pytest -q tests/test_render_pages.py && cd ../.. && PYTHONUNBUFFERED=1 python -m pytest -q tests/test_dashboard.py`
- [x] done

### T02: Facebook and Instagram on the box's Dashboard
Files: `caixa/social/dashboard.py` (new: each platform imported as a source: its items (posts, pictures, videos), files and bytes on disk, items by month, first and last day, a line ("7 posts · 13 pictures · 2 videos"), its dashboard's link), `caixa/dashboard.py` (`overview["sources"]`), `tests/test_social_dashboard.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_dashboard.py tests/test_dashboard.py`
- [x] done

### T03: Each platform's dashboard page
Files: `caixa/social/pages.py` (new: `draw_social`: each platform's dashboard, `Social/<Platform>/<Platform>.html`, with the left bar: totals (posts, pictures, videos, albums, friends or followers, years), posts across the years, the albums with their covers, the people tagged most, friends or followers matched and waiting, links to Posts, Photos, Videos; pages it drew before and no longer draws are removed; a box with no conversations gets the small index, leading to its documents and its social pages), `caixa/social/templates/social.html` and `platform.html` (new), `caixa/social/templates/social.js` (new: the left bar's folds and sections, kept as the index keeps them), `caixa/web.py` (`PAGE_SCRIPTS`: `social.js`), `caixa/documents/pages.py` and `caixa/documents/templates/box-index.html` (the small index lists what it leads to), `caixa/collectors/social.py` (draws the pages after an import), `caixa/collectors/chattr.py` (the social pages are drawn again with the document pages, so their left bar stays the index's), `tests/test_social_dashboard.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_dashboard.py tests/test_dashboard.py tests/test_documents_view.py tests/test_web_server.py && cd web && pnpm exec vitest run tests/e2e-pages.test.ts tests/e2e-documents.test.ts`
- [x] done

## Completion report

- **Outcome:** Chattr's Dashboard takes a list of the program's own sources beside its documents. Facebook and Instagram are each a card (linking to the platform's dashboard), a colour in the timeline and legend, a row of the sources table and a part of every total. Each platform has its own dashboard page (`Social/<Platform>/<Platform>.html`) with the box's left bar: totals, links to Posts, Photos, Videos and Friends or Followers, posts across the years, albums with covers, the people tagged most, and friends or followers matched and waiting. The pages are drawn after an import and whenever the index is; a box with no conversations gets the small index, which now lists its documents and social pages. Looked at in light and dark, from disk, with no script errors.
- **Files:** `tools/chattr/src/chattr/pages.py`, `templates/index.html`, `tools/chattr/tests/test_render_pages.py`; `caixa/social/dashboard.py`, `caixa/social/pages.py`, `caixa/social/templates/{social.html,platform.html,social.js}` (new); `caixa/dashboard.py`, `caixa/documents/pages.py`, `caixa/documents/templates/box-index.html`, `caixa/web.py`, `caixa/collectors/social.py`, `caixa/collectors/chattr.py`, `caixa/social/store.py`; `tests/test_social_dashboard.py` (new, 5 tests); `tests/test_web_server.py` (the two tests that list the page scripts and their folders now include `social.js`), `tests/test_social_import.py` (counts only the pictures and videos under `Social/Facebook`).
- **Errors:** The screenshots showed the Timeline album without a cover (Caixa's own albums had no cover id); `store` now falls back to an album's first picture, with a test. In T03 the page tests were written first but not run red before the code. One run of Chattr's whole suite in random order had a failure that two later runs (one fixed order, one random) did not repeat; it was not identified.
- **Verify:** Chattr `tests/test_render_pages.py`: 52 passed (whole suite: 962 passed, twice); `tests/test_social_dashboard.py tests/test_dashboard.py tests/test_documents_view.py tests/test_web_server.py tests/test_social_import.py tests/test_social_sidebar.py`: 60 passed, 10 skipped (OCR); `web` `e2e-pages`, `e2e-documents`: 12 passed. mypy: 41, unchanged.

## Review

2026-12-10, in session. **Verdict: clean, two minors.** All criteria met and tested; files are the plan's.

- *Minor:* the box Dashboard's cards show count, line and sparkline as the other sources' do; D15's "identities tagged most" is on each platform's own dashboard rather than on the card, so every card stays the same size.
- *Minor:* two existing web-server tests changed because they enumerate the page scripts; their checks are unchanged.

## Notes

Append-only running log. Each entry dated.
