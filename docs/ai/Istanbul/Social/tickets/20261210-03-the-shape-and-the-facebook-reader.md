---
id: 20261210-03-the-shape-and-the-facebook-reader
title: "The shape and the Facebook reader"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: [20261210-01-synthetic-facebook-and-instagram-exports]
subtasks: []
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

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
