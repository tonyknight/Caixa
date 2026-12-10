---
id: 20261210-13-find-and-identity-pages
title: Find and identity pages
type: feature
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on:
- 20261210-10-posts
- 20261210-07-people-friends-followers-and-tags
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

Find and identity pages (R12): captions and album names in the find box, and the identity page's
Social group of the posts they are tagged in.

## Acceptance criteria

- [ ] The find box finds a post by a caption word (kind `post`, linking to the post on Posts) and an album by its name (kind `album`); its results list both kinds.
- [ ] A matched identity's page lists its posts under **Social**, each linking to the post.
- [ ] From disk and served; screenshots looked at (R14).

## Context

R12, D17. `caixa/dashboard.py` (`find`), Chattr `find.js` (`FOUND`), `pages.py` (`page_links`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

### T01: Posts and albums in the find box
Files: `tools/chattr/src/chattr/find.py` (`post` and `album` among the kinds a program's rows may be), `tools/chattr/src/chattr/templates/find.js` (their headings: Posts, Albums), `caixa/social/find.py` (new: a row for each post, by its caption (or its place and date when it has none), linking to the post on its Posts page, and for each album, linking to it on its Photos page), `caixa/dashboard.py` (`find` adds them), `caixa/social/store.py` (a post's item says its page and anchor, so served search inside the texts links to the post), `tests/test_social_find.py` (new), `tools/chattr/tests/test_find.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_find.py tests/test_dashboard.py tests/test_social_store.py && cd tools/chattr && python -m pytest -q tests/test_find.py`
- [x] done

### T02: The Social group on an identity's page
Files: `tools/chattr/src/chattr/pages.py` (a group of a program's links may name its `source` (default PDF): its entries carry that source's badge and filter, and count under it; a link keeps its `#anchor`), `tools/chattr/src/chattr/templates/page.html` (the entries' source), `caixa/social/people.py` (`person_links`: for each identity tagged in posts, a Social group per platform: each post by date and caption, linking to it), `caixa/documents/people.py` (`person_links` adds them), `caixa/service.py` (after a social import that tags identities, people's pages are drawn again, or wait for Update the pages in Caixa's window), `tests/test_social_find.py`, `tools/chattr/tests/test_render_pages.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_find.py tests/test_documents_people.py tests/test_social_import.py && cd tools/chattr && python -m pytest -q tests/test_render_pages.py && cd ../../web && pnpm exec vitest run tests/e2e-people.test.ts tests/e2e-find.test.ts`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
