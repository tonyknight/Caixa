---
id: 20261210-12-friends-and-followers
title: "Friends and Followers"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: [20261210-07-people-friends-followers-and-tags, 20261210-09-the-dashboards]
subtasks: []
---

## Description

Friends and Followers (R11, D16): the tiles in the identities' UI, the filters, the text field to
match by hand and the drag onto categories, served.

## Acceptance criteria

- [ ] `Social/Facebook/Friends.html` and `Social/Instagram/Followers.html` show each name as a tile in the identities' UI; matched ones with their identity's tile and category.
- [ ] Filters: matched and waiting; on Instagram, followers and following.
- [ ] Served and not read-only: a waiting tile's text field matches it to an identity with suggestions; dragging a tile onto a category or subcategory in the left bar makes it an identity there; neither tool from disk or read-only.
- [ ] End-to-end checks cover matching and dragging; screenshots looked at (R14).

## Context

R11, D16. Chattr `index.js` (tiles, Names to match field, drag and drop), `caixa/service.py`.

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
