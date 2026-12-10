---
id: 20261210-04-the-instagram-reader
title: The Instagram reader
type: feature
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on:
- 20261210-03-the-shape-and-the-facebook-reader
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

The Instagram reader (R2) into the same shape: posts in both schemas, stories, archived posts,
profile photos, cross-posts, GPS, user tags, followers and following.

## Acceptance criteria

- [ ] `caixa/social/instagram.py` reads the synthetic export from zip or folder, finding files by name wherever they are (`media/` or `content/`, `stories.json` or `other_content.json`).
- [ ] `posts.json` (label_values) and `posts_1.json` (media list) both read; carousels keep their order.
- [ ] Stories and archived posts kept as their kinds; profile photos; videos.
- [ ] `cross_post_source` marked (D10); GPS from EXIF and from Latitude/Longitude labels.
- [ ] Followers and following with their usernames and dates; user tags.
- [ ] Results match the builder's expected counts.

## Context

R2, D2, D10. The guide's Instagram section.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

### T01: What both Meta readers share
Files: `caixa/social/meta.py` (new: `mend`, finding an export's top folders for a platform, the export's files by name across its parts, loading JSON, a list under one of several keys, a position from EXIF-like entries), `caixa/social/facebook.py` (uses it; nothing else changes).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_model.py tests/test_social_facebook.py`
- [x] done

### T02: The Instagram reader
Files: `caixa/social/instagram.py` (new: `find_roots`, `read`: posts in both schemas wherever they are (`media/` or `content/`), carousels in order, captions, GPS from labels and EXIF, tagged users, cross-posts, stories (`stories.json`, and `other_content.json` items not already read), archived posts, profile photos, reposts left out and counted, followers and following, message threads; Caixa's albums Posts, Stories, Archived and Profile pictures; a Facebook export named), `tests/test_social_instagram.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_model.py tests/test_social_facebook.py tests/test_social_instagram.py tests/test_social_family.py`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
