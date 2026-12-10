---
id: 20261210-13-find-and-identity-pages
title: "Find and identity pages"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: [20261210-10-posts, 20261210-07-people-friends-followers-and-tags]
subtasks: []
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

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
