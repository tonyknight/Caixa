---
id: 20261210-03-the-shape-and-the-facebook-reader
title: The shape and the Facebook reader
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: The shape (model.py) and the Facebook reader
parent:
depends_on:
- 20261210-01-synthetic-facebook-and-instagram-exports
subtasks: []
plan_status: done
---
## Description

The platform-agnostic shape (D18) and the Facebook reader (R2): find the files in an export from a
zip or folder, mend Meta's text, apply D2, and produce posts, media, albums, tags, places and
friends. Writes nothing.

## Acceptance criteria

- [x] `caixa/social/model.py` defines `Post`, `Media`, `Album`, `Connection`, `Tag` and left-out counts.
- [x] `caixa/social/facebook.py` reads the synthetic export from its zip, its folder, or a folder inside it; a messages-only or Instagram export is named as such.
- [x] D2 exactly: photo/video posts, check-ins and shared memories with a picture, cross-posts kept; statuses, link-shares, reshares, posts on others' profiles, comments, likes left out and counted; IPs dropped from metadata.
- [x] Albums with their pictures, covers and descriptions; uncategorized pictures marked for Timeline; profile and cover photos; videos.
- [x] Tags, places and GPS from posts and media; friends and removed friends with their dates.
- [x] Double-encoded text mended; millisecond timestamps recognized; times in UTC.
- [x] Results match the builder's expected counts.

## Context

R2, D2, D7, D18. Chattr: `parsers/messenger_parser.py` (text mending), `meta_friends.py` (friends files). `caixa/collectors/inputs.py` (zip and folder inputs).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: The shape
Files: `caixa/social/__init__.py` (new), `caixa/social/model.py` (new: `Media`, `Post`, `Album`, `Connection`, `Export` with its left-out counts, `seconds` for timestamps in seconds or milliseconds, `without_ips` for the export's metadata, `Export.dates` for D7: a picture's date is its earliest post's, else its own `creation_timestamp`), `tests/test_social_model.py` (new).
Notes: a tag is a name on its post (`Post.tags`); a separate `Tag` type is not needed.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_model.py`
- [x] done

### T02: The Facebook reader
Files: `caixa/social/facebook.py` (new: `find_roots` from a folder, a folder inside an export or the parts of a split export; `read`: D2, mended text, albums by their media folder with Timeline for the rest, uncategorized photos, videos, tags, places, GPS, friends and removed friends, the owner's name, message threads counted; a messages-only or Instagram export named), `tests/test_social_facebook.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_model.py tests/test_social_facebook.py tests/test_social_family.py`
- [x] done

## Completion report

- **Outcome:** `caixa/social/model.py` is the one shape every platform reads into (media, posts, albums, connections, the export with its left-out counts and notes; a picture's date by D7). `caixa/social/facebook.py` finds a Facebook export (its folder, a folder inside it, a folder holding several exports, or the unpacked parts of a split export) and reads it: exactly the synthetic export's expected posts, left-out counts, pictures, videos, albums, Timeline, tags, friends, cross-post and thread.
- **Files:** `caixa/social/__init__.py`, `caixa/social/model.py`, `caixa/social/facebook.py` (new); `tests/test_social_model.py` (4 tests), `tests/test_social_facebook.py` (11 tests).
- **Errors:** In T02 the reader was written before its test was run; red was then confirmed by running the tests without the reader (ImportError), before committing.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_model.py tests/test_social_facebook.py tests/test_social_family.py`: 28 passed. mypy: 41, unchanged.

## Review

2026-12-10, in session. **Verdict: clean, two minors.** All acceptance criteria are asserted against the fixture's stated counts; the files touched are the plan's; commits follow the format.

- *Minor:* T02's red was confirmed after the code was written (see Errors), not before.
- *Minor:* a split export's parts are recognized when one holds `your_facebook_activity` or is named `facebook…`; a part named otherwise that holds only `connections/` would be missed. Real split exports keep the `facebook-…` name; to be checked in the maintainer's trial.

## Notes

Append-only running log. Each entry dated.
