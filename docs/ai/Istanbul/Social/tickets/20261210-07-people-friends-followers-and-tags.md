---
id: 20261210-07-people-friends-followers-and-tags
title: 'People: friends, followers and tags'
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

Status: in-progress
Current task: T02

### T01: Friends, followers and tags as found names, matched by the rule
Files: `caixa/social/people.py` (new: `record`: each connection a found name (`friend` or `follower`), linked from its connection row; each tagged person a found name (`photo_tag`) linked to the post's item; `link`: an identity matched to a tag is linked to the post and its pictures (`item_people`, role `depicted`), and only then, recomputed each time so an undone match unlinks), `caixa/identities/names.py` (friends and followers are listed in their own views, not in Names to match; a name with no space is also matched by the same username (an Instagram handle) as "the same username", a sure match; matching a follower keeps the username as the identity's Instagram username, a friend's name as a Facebook name), `caixa/dashboard.py` (the Names to match count leaves friends and followers out), `caixa/collectors/social.py` (after storing: record, the sure matches, links; a "people" step), `tests/test_social_people.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_people.py tests/test_identities_names.py tests/test_dashboard.py tests/test_social_import.py`
- [x] done

### T02: Matching by hand, a name dragged onto a category, through the service
Files: `caixa/service.py` (`identities.new` takes an optional `category` and `subcategory`: the identity made of the name goes there, as a dragged identity does; every decision about names relinks the social posts), `caixa/social/people.py` (`make_identity`), `tests/test_social_people.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_people.py tests/test_identities_names.py tests/test_service_people.py tests/test_dashboard.py`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
