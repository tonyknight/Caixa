---
id: 20261210-04-the-instagram-reader
title: "The Instagram reader"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: [20261210-03-the-shape-and-the-facebook-reader]
subtasks: []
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

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
