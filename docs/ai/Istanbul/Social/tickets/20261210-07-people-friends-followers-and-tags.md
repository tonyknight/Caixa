---
id: 20261210-07-people-friends-followers-and-tags
title: 'People: friends, followers and tags'
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Friends, followers, tags as found names; sure matches; by hand; drag to category
parent:
depends_on:
- 20261210-06-the-facebook-and-instagram-importers
subtasks: []
plan_status: done
---
## Description

People (R6, D16, D17): friends, followers and tagged people as found names, matched only by the
Names to match rule; matching by hand; dragging a name onto a category to make it an identity; the
service calls; matched identities linked to their posts and pictures.

## Acceptance criteria

- [x] Friends and removed friends are found names with source `friend`, followers and following `follower`, tags `photo_tag` linked to the post's items; each connection keeps its relation.
- [x] A same-name (or alias) match, or for Instagram a known handle, is matched by itself; nothing else.
- [x] Service calls (served, not read-only): match a found name to an identity, undo it, make a new identity of it in a category or subcategory (the drag).
- [x] A matched identity gets `item_people` rows (role `depicted`) for the posts and pictures it is tagged in; later imports apply decisions by themselves.
- [x] Friends and followers do not appear in Names to match or its count.
- [x] Unmatched names never become identities by themselves.

## Context

R6, D16, D17. `caixa/identities/names.py` (`match_sure`, decisions), `caixa/identities/authors.py` (`match`), `caixa/service.py` (people RPCs, `people.subcategory.*`), index.js drag and drop.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: Friends, followers and tags as found names, matched by the rule
Files: `caixa/social/people.py` (new: `record`: each connection a found name (`friend` or `follower`), linked from its connection row; each tagged person a found name (`photo_tag`) linked to the post's item; `link`: an identity matched to a tag is linked to the post and its pictures (`item_people`, role `depicted`), and only then, recomputed each time so an undone match unlinks), `caixa/identities/names.py` (friends and followers are listed in their own views, not in Names to match; a name with no space is also matched by the same username (an Instagram handle) as "the same username", a sure match; matching a follower keeps the username as the identity's Instagram username, a friend's name as a Facebook name), `caixa/dashboard.py` (the Names to match count leaves friends and followers out), `caixa/collectors/social.py` (after storing: record, the sure matches, links; a "people" step), `tests/test_social_people.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_people.py tests/test_identities_names.py tests/test_dashboard.py tests/test_social_import.py`
- [x] done

### T02: Matching by hand, a name dragged onto a category, through the service
Files: `caixa/service.py` (`identities.new` takes an optional `category` and `subcategory`: the identity made of the name goes there, as a dragged identity does; every decision about names relinks the social posts), `caixa/social/people.py` (`make_identity`), `tests/test_social_people.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_people.py tests/test_identities_names.py tests/test_service_people.py tests/test_dashboard.py`
- [x] done

## Completion report

- **Outcome:** Friends, removed friends, followers, following and tagged people become found names at import (`caixa/social/people.py`). Only sure matches are made by themselves: the same name, or for a handle the same username an identity is known by. Identities matched to tags are linked to the post and its pictures (`depicted`), recomputed after every decision so an undone match unlinks. Friends and followers stay out of Names to match and its count. Through the service: `identities.match` matches one by hand (a follower's username becomes the identity's Instagram username), `identities.new` with `category`/`subcategory` makes an identity of a dragged name in that category; decisions hold for later imports.
- **Files:** `caixa/social/people.py` (new), `caixa/identities/names.py`, `caixa/dashboard.py`, `caixa/collectors/social.py`, `caixa/service.py`, `tests/test_social_people.py` (new, 7 tests).
- **Errors:** An Instagram thread does not make Rui an identity until the owner names his handle, so the follower test now names him first (an identity with his Instagram username). The service's decision helper looked a decided name up in Names to match, which now leaves friends out; it looks in the name's own source.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_people.py tests/test_identities_names.py tests/test_service_people.py tests/test_dashboard.py`: 43 passed; identity, document-people, tags, extra people and social import suites: 49 passed. mypy: 41, unchanged.

## Review

2026-12-10, in session. **Verdict: clean, one minor.** Red then green for both tasks; the by-hand tests failed (StopIteration, no relink) until T02. `found_names` changes are additive (a username match counts as "the same name", so Match all may use it).

- *Minor:* Instagram tagged users are matched by username only; a tag naming someone whose handle the owner has not named waits in Names to match (as any tag does).

## Notes

Append-only running log. Each entry dated.
