---
id: 20261210-13-find-and-identity-pages
title: Find and identity pages
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Posts and albums in find; Social group on identity pages
parent:
depends_on:
- 20261210-10-posts
- 20261210-07-people-friends-followers-and-tags
subtasks: []
plan_status: done
---
## Description

Find and identity pages (R12): captions and album names in the find box, and the identity page's
Social group of the posts they are tagged in.

## Acceptance criteria

- [x] The find box finds a post by a caption word (kind `post`, linking to the post on Posts) and an album by its name (kind `album`); its results list both kinds.
- [x] A matched identity's page lists its posts under **Social**, each linking to the post.
- [x] From disk and served; screenshots looked at (R14).

## Context

R12, D17. `caixa/dashboard.py` (`find`), Chattr `find.js` (`FOUND`), `pages.py` (`page_links`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: Posts and albums in the find box
Files: `tools/chattr/src/chattr/find.py` (`post` and `album` among the kinds a program's rows may be), `tools/chattr/src/chattr/templates/find.js` (their headings: Posts, Albums), `caixa/social/find.py` (new: a row for each post, by its caption (or its place and date when it has none), linking to the post on its Posts page, and for each album, linking to it on its Photos page), `caixa/dashboard.py` (`find` adds them), `caixa/social/store.py` (a post's item says its page and anchor, so served search inside the texts links to the post), `tests/test_social_find.py` (new), `tools/chattr/tests/test_find.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_find.py tests/test_dashboard.py tests/test_social_store.py && cd tools/chattr && python -m pytest -q tests/test_find.py`
- [x] done

### T02: The Social group on an identity's page
Files: `tools/chattr/src/chattr/pages.py` (a group of a program's links may name its `source` (default PDF): its entries carry that source's badge and filter, and count under it; a link keeps its `#anchor`), `tools/chattr/src/chattr/templates/page.html` (the entries' source), `caixa/social/people.py` (`person_links`: for each identity tagged in posts, a Social group per platform: each post by date and caption, linking to it), `caixa/documents/people.py` (`person_links` adds them), `caixa/service.py` (after a social import that tags identities, people's pages are drawn again, or wait for Update the pages in Caixa's window), `tests/test_social_find.py`, `tools/chattr/tests/test_render_pages.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_find.py tests/test_documents_people.py tests/test_social_import.py && cd tools/chattr && python -m pytest -q tests/test_render_pages.py && cd ../../web && pnpm exec vitest run tests/e2e-people.test.ts tests/e2e-find.test.ts`
- [x] done

## Completion report

- **Outcome:** The find box finds each post by its caption (or place and date), with the people tagged as other words, and each album by its name; they are listed under **Posts** and **Albums** and link to the post or the album. Served search inside the texts leads to a post too, because each post item records its page and anchor. An identity tagged in posts has a **Social: Facebook** (or Instagram) group on its page: each post is an entry on its day, with the platform's badge and filter chip and a link to the post (anchor kept), and the page counts "Posts they are tagged in". People's pages are redrawn after a social import that tags someone, or wait for Update the pages in Caixa's window. Looked at as screenshots.
- **Files:** `tools/chattr/src/chattr/find.py`, `templates/find.js`, `pages.py`, `templates/page.html`, `templates/base.html`, `tools/chattr/tests/test_find.py` (1 test), `test_render_pages.py` (1 test); `caixa/social/find.py` (new), `caixa/social/people.py` (`person_links`), `caixa/dashboard.py`, `caixa/documents/people.py`, `caixa/social/store.py`, `caixa/service.py`; `tests/test_social_find.py` (new, 3 tests).
- **Errors:** The service answers text search with `hits`, not `texts` (test corrected). A group's `source` was dropped by the copy of the links Chattr keeps for drawing in parallel; it is kept now.
- **Verify:** Chattr `test_find.py` 8, `test_render_pages.py` 53 passed; `tests/test_social_find.py tests/test_documents_people.py tests/test_social_import.py` and the other social suites: 63 passed; `web` `e2e-people`, `e2e-find`, `e2e-social`: 13 passed. mypy: 41, unchanged.

## Review

2026-12-10, in session. **Verdict: clean, one minor.** Red then green for both tasks; today's identity-page and find browser tests pass unchanged.

- *Minor:* an identity page's opening line ("8 items, from … to …") takes its span from the messages when there are any, so a post tagged years before shows in the calendar and among the entries but not in that line. Documents behave the same today.

## Notes

Append-only running log. Each entry dated.
