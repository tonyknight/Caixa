---
id: 20261210-03-the-shape-and-the-facebook-reader
title: The shape and the Facebook reader
type: feature
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on:
- 20261210-01-synthetic-facebook-and-instagram-exports
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

The platform-agnostic shape (D18) and the Facebook reader (R2): find the files in an export from a
zip or folder, mend Meta's text, apply D2, and produce posts, media, albums, tags, places and
friends. Writes nothing.

## Acceptance criteria

- [ ] `caixa/social/model.py` defines `Post`, `Media`, `Album`, `Connection`, `Tag` and left-out counts.
- [ ] `caixa/social/facebook.py` reads the synthetic export from its zip, its folder, or a folder inside it; a messages-only or Instagram export is named as such.
- [ ] D2 exactly: photo/video posts, check-ins and shared memories with a picture, cross-posts kept; statuses, link-shares, reshares, posts on others' profiles, comments, likes left out and counted; IPs dropped from metadata.
- [ ] Albums with their pictures, covers and descriptions; uncategorized pictures marked for Timeline; profile and cover photos; videos.
- [ ] Tags, places and GPS from posts and media; friends and removed friends with their dates.
- [ ] Double-encoded text mended; millisecond timestamps recognized; times in UTC.
- [ ] Results match the builder's expected counts.

## Context

R2, D2, D7, D18. Chattr: `parsers/messenger_parser.py` (text mending), `meta_friends.py` (friends files). `caixa/collectors/inputs.py` (zip and folder inputs).

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

### T01: The shape
Files: `caixa/social/__init__.py` (new), `caixa/social/model.py` (new: `Media`, `Post`, `Album`, `Connection`, `Export` with its left-out counts, `seconds` for timestamps in seconds or milliseconds, `without_ips` for the export's metadata, `Export.dates` for D7: a picture's date is its earliest post's, else its own `creation_timestamp`), `tests/test_social_model.py` (new).
Notes: a tag is a name on its post (`Post.tags`); a separate `Tag` type is not needed.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_model.py`
- [x] done

### T02: The Facebook reader
Files: `caixa/social/facebook.py` (new: `find_roots` from a folder, a folder inside an export or the parts of a split export; `read`: D2, mended text, albums by their media folder with Timeline for the rest, uncategorized photos, videos, tags, places, GPS, friends and removed friends, the owner's name, message threads counted; a messages-only or Instagram export named), `tests/test_social_facebook.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_model.py tests/test_social_facebook.py tests/test_social_family.py`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
