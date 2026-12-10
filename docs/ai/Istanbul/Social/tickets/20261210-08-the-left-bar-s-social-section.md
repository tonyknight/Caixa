---
id: 20261210-08-the-left-bar-s-social-section
title: The left bar's Social section
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: 'Social section in the left bar: tree of links in Chattr, built from the box'
parent:
depends_on:
- 20261210-06-the-facebook-and-instagram-importers
subtasks: []
plan_status: done
---
## Description

The left bar's Social section (R7, D11): Chattr's `links` slot accepts a tree, and Caixa gives it
each platform with its entries (Posts, Photos ▸ albums, Videos, Friends or Followers).

## Acceptance criteria

- [x] A link in `links` may carry `links` beneath it, drawn with a fold as Mail's accounts and labels; today's flat groups draw exactly as before.
- [x] After an import: Social ▸ Facebook ▸ Posts, Photos ▸ each album, Videos, Friends; Social ▸ Instagram ▸ Posts, Photos ▸ Posts, Stories, Archived, Profile pictures, Videos, Followers; entries with nothing in them are not drawn; counts on every entry.
- [x] No Social section before any import; the same left bar on the index, the document pages and the Social pages; folds remembered.
- [x] Chattr's tests and today's end-to-end tests of the index and document pages pass; screenshots looked at (R14).

## Context

R7, D11. `tools/chattr/src/chattr/templates/sidebar.html`, `sidebar.css`, `index.js` (folds), `caixa/documents/templates/document.js`, `caixa/documents/view.py` (`index_links`), `caixa/documents/sidebar.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: A tree of links in Chattr's left bar
Files: `tools/chattr/src/chattr/templates/sidebar.html` (a link in `links` may carry `links` beneath it, and a `key` naming its fold: drawn as Mail's accounts and labels, with a fold and a nested list, at any depth; a flat link draws exactly as before), `tools/chattr/src/chattr/templates/sidebar.css` (the nested links' indents in Collections), `tools/chattr/src/chattr/pages.py` (`render_index`'s docstring: the tree), `tools/chattr/tests/test_render_pages.py`.
Verify: `cd tools/chattr && python -m pytest -q tests/test_render_pages.py && cd ../.. && PYTHONUNBUFFERED=1 python -m pytest -q tests/test_documents_view.py`
- [x] done

### T02: Social ▸ Facebook and Instagram, from the box
Files: `caixa/social/sidebar.py` (new: the Social group from the master: each platform imported, with Posts, Photos and each album, Videos, Friends (Facebook) or Followers (Instagram), counts on each, entries with nothing left out), `caixa/documents/view.py` (`index_links` adds it after Documents), `caixa/service.py` (after a Facebook or Instagram import the index is drawn again, as after a PDF import), `tests/test_social_sidebar.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_sidebar.py tests/test_documents_view.py tests/test_dashboard.py tests/test_social_import.py && cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-documents.test.ts tests/e2e-pages.test.ts`
- [x] done

## Completion report

- **Outcome:** Chattr's left bar takes a tree of links (a link may carry links beneath it and a `key` for its fold, at any depth), drawn and folded as Mail's accounts and labels; flat links are unchanged. Caixa gives it **Social ▸ Facebook ▸ Posts, Photos ▸ each album, Videos, Friends** and **Instagram ▸ Posts, Photos ▸ Posts, Stories, Archived, Profile pictures, Videos, Followers**, with counts, nothing empty, and no Social section before an import. The index (and the left bar the document pages carry) is drawn again after a social import. Looked at as screenshots, folded and open.
- **Files:** `tools/chattr/src/chattr/templates/sidebar.html`, `sidebar.css`, `pages.py` (docstring), `tools/chattr/tests/test_render_pages.py` (1 test); `caixa/social/sidebar.py` (new), `caixa/documents/view.py` (`index_links`), `caixa/service.py` (`SOCIAL_COLLECTORS`, `_index_follows_social`); `tests/test_social_sidebar.py` (new, 3 tests).
- **Errors:** A test checked that "Instagram" was absent from Facebook's entries, but Facebook has an album called *Instagram Photos*; it now checks Instagram's link.
- **Verify:** Chattr `tests/test_render_pages.py`: 51 passed; `tests/test_social_sidebar.py tests/test_documents_view.py tests/test_dashboard.py tests/test_social_import.py`: 32 passed, 10 skipped (OCR); `web` `e2e-categories`, `e2e-documents`, `e2e-pages`: 20 passed. mypy: 41, unchanged.

## Review

2026-12-10, in session. **Verdict: clean, one minor.** Acceptance criteria met and tested; red then green for both tasks; today's end-to-end tests unchanged and passing.

- *Minor:* the entries link to the platform pages that tickets 09–11 draw (`Facebook.html`, `Posts.html`, `Photos.html`, `Videos.html`, `Friends.html`); until those tickets are done the links lead nowhere. A box whose only imports are social (no messages) has no Chattr index yet; ticket 09 gives it the small index the PDF import uses.

## Notes

Append-only running log. Each entry dated.
