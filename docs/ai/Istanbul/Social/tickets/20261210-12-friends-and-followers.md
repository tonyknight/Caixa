---
id: 20261210-12-friends-and-followers
title: Friends and Followers
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Friends and Followers pages; filters; match by name; drag to a category
parent:
depends_on:
- 20261210-07-people-friends-followers-and-tags
- 20261210-09-the-dashboards
subtasks: []
plan_status: done
---
## Description

Friends and Followers (R11, D16): the tiles in the identities' UI, the filters, the text field to
match by hand and the drag onto categories, served.

## Acceptance criteria

- [x] `Social/Facebook/Friends.html` and `Social/Instagram/Followers.html` show each name as a tile in the identities' UI; matched ones with their identity's tile and category.
- [x] Filters: matched and waiting; on Instagram, followers and following.
- [x] Served and not read-only: a waiting tile's text field matches it to an identity with suggestions; dragging a tile onto a category or subcategory in the left bar makes it an identity there; neither tool from disk or read-only.
- [x] End-to-end checks cover matching and dragging; screenshots looked at (R14).

## Context

R11, D16. Chattr `index.js` (tiles, Names to match field, drag and drop), `caixa/service.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: The Friends and Followers pages
Files: `caixa/social/pages.py` (`Social/Facebook/Friends.html` and `Social/Instagram/Followers.html`: each person once (a follower who is also followed is one tile), as a tile in the identities' look (Chattr's `tiles.css`, face colour and initials): the name, what they are (friend since…, removed friend, follower, following), and either their identity (its name and category, a link to its page) or "waiting to be matched"; filters for matched and waiting, and on Instagram for followers and following (hidden until the script shows them); each tile carries its found name's id and status for the tools; the first screen in the page, the rest as data pieces), `caixa/social/templates/people.html` (new), `social.html` (styles), `tests/test_social_friends.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_friends.py tests/test_social_dashboard.py`
- [x] done

### T02: Filters, matching by name and dragging onto a category
Files: `caixa/social/templates/social.js` (on a Friends or Followers page: the filters; served and not read-only only: on each waiting tile a field to type an identity's name, with the box's identities as suggestions and the best match first, matched with `identities.match`; a waiting tile can be dragged onto a category or subcategory in the left bar, which makes an identity of it there with `identities.new`; the tile then shows its identity), `web/tests/e2e-social.test.ts` (from disk: filters, no tools; served by `caixa serve`: a friend matched by name, another dragged onto Family, both kept by the box).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_friends.py tests/test_web_server.py && cd web && pnpm exec vitest run tests/e2e-social.test.ts`
- [x] done

## Completion report

- **Outcome:** `Social/Facebook/Friends.html` and `Social/Instagram/Followers.html` show each person once, as a tile in the identities' style. The tile says what they are (friend since…, removed friend, follower · following) and either their identity (name, category, link to its page) or "waiting to be matched". Filters cover matched and waiting, and on Instagram followers and following; long lists are data pieces. Served and not read-only, a waiting tile takes an identity's name (suggestions, best match first) and is matched, or is dragged onto a category or subcategory in the left bar and made an identity there. Both were checked through a real `caixa serve`. From disk the page only shows. Looked at as a screenshot.
- **Files:** `caixa/social/pages.py`, `caixa/social/templates/{people.html,person.html}` (new), `social.js`; `tests/test_social_friends.py` (new, 3 tests); `web/tests/e2e-social.test.ts` (2 more: from disk, and served).
- **Errors:** The dashboard's count of friends unpacked four columns of the connections query, which T01 widened; it reads them by index now. My served test first read `jobs.list` as `{jobs}`; it returns a list.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_friends.py tests/test_social_dashboard.py`: 8 passed; `tests/test_social_friends.py tests/test_web_server.py tests/test_social_people.py`: 33 passed; `web` `e2e-social`: 7 passed. mypy: 41, unchanged.

## Review

2026-12-10, in session. **Verdict: clean, one minor.** Red then green for both tasks.

- *Minor:* after a match or a drag, the tile changes at once, but the box's other pages show it only when they are next drawn: at once when Caixa redraws them, or after **Update the pages** in Caixa's window, as with any change to people.

## Notes

Append-only running log. Each entry dated.
