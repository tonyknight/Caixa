---
id: 20261210-07-people-friends-followers-and-tags
title: "People: friends, followers and tags"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: [20261210-06-the-facebook-and-instagram-importers]
subtasks: []
---

## Description

People (R6, D16, D17): friends, followers and tagged people as found names, matched only by the
Names to match rule; matching by hand; dragging a name onto a category to make it an identity; the
service calls; matched identities linked to their posts and pictures.

## Acceptance criteria

- [ ] Friends and removed friends are found names with source `friend`, followers and following `follower`, tags `photo_tag` linked to the post's items; each connection keeps its relation.
- [ ] A same-name (or alias) match, or for Instagram a known handle, is matched by itself; nothing else.
- [ ] Service calls (served, not read-only): match a found name to an identity, undo it, make a new identity of it in a category or subcategory (the drag).
- [ ] A matched identity gets `item_people` rows (role `depicted`) for the posts and pictures it is tagged in; later imports apply decisions by themselves.
- [ ] Friends and followers do not appear in Names to match or its count.
- [ ] Unmatched names never become identities by themselves.

## Context

R6, D16, D17. `caixa/identities/names.py` (`match_sure`, decisions), `caixa/identities/authors.py` (`match`), `caixa/service.py` (people RPCs, `people.subcategory.*`), index.js drag and drop.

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
