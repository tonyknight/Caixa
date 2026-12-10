---
id: 20261210-08-the-left-bar-s-social-section
title: The left bar's Social section
type: feature
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on:
- 20261210-06-the-facebook-and-instagram-importers
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

The left bar's Social section (R7, D11): Chattr's `links` slot accepts a tree, and Caixa gives it
each platform with its entries (Posts, Photos ▸ albums, Videos, Friends or Followers).

## Acceptance criteria

- [ ] A link in `links` may carry `links` beneath it, drawn with a fold as Mail's accounts and labels; today's flat groups draw exactly as before.
- [ ] After an import: Social ▸ Facebook ▸ Posts, Photos ▸ each album, Videos, Friends; Social ▸ Instagram ▸ Posts, Photos ▸ Posts, Stories, Archived, Profile pictures, Videos, Followers; entries with nothing in them are not drawn; counts on every entry.
- [ ] No Social section before any import; the same left bar on the index, the document pages and the Social pages; folds remembered.
- [ ] Chattr's tests and today's end-to-end tests of the index and document pages pass; screenshots looked at (R14).

## Context

R7, D11. `tools/chattr/src/chattr/templates/sidebar.html`, `sidebar.css`, `index.js` (folds), `caixa/documents/templates/document.js`, `caixa/documents/view.py` (`index_links`), `caixa/documents/sidebar.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

### T01: A tree of links in Chattr's left bar
Files: `tools/chattr/src/chattr/templates/sidebar.html` (a link in `links` may carry `links` beneath it, and a `key` naming its fold: drawn as Mail's accounts and labels, with a fold and a nested list, at any depth; a flat link draws exactly as before), `tools/chattr/src/chattr/templates/sidebar.css` (the nested links' indents in Collections), `tools/chattr/src/chattr/pages.py` (`render_index`'s docstring: the tree), `tools/chattr/tests/test_render_pages.py`.
Verify: `cd tools/chattr && python -m pytest -q tests/test_render_pages.py && cd ../.. && PYTHONUNBUFFERED=1 python -m pytest -q tests/test_documents_view.py`
- [x] done

### T02: Social ▸ Facebook and Instagram, from the box
Files: `caixa/social/sidebar.py` (new: the Social group from the master: each platform imported, with Posts, Photos and each album, Videos, Friends (Facebook) or Followers (Instagram), counts on each, entries with nothing left out), `caixa/documents/view.py` (`index_links` adds it after Documents), `caixa/service.py` (after a Facebook or Instagram import the index is drawn again, as after a PDF import), `tests/test_social_sidebar.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_sidebar.py tests/test_documents_view.py tests/test_dashboard.py tests/test_social_import.py && cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-documents.test.ts tests/e2e-pages.test.ts`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
