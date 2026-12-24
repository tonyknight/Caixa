---
id: 20261224-10-thumbnails-video-stills-and-face-pictures
title: "Thumbnails, video stills and face pictures"
type: feature
priority: medium
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ""
parent:
depends_on:
- 20261224-05-the-speed-trial
- 20261224-08-jpegs-from-heic-raw-and-tiff
- 20261224-09-reading-all-the-metadata
subtasks: []
---
## Description

Both thumbnails for every photo, at the specification ticket 5 settled; a still for each video when
FFmpeg is there; and pictures cut from the faces the photos already name.

## Acceptance criteria

- [ ] The thumbnail cases in the Rules, section 10, pass; no thumbnail carries metadata.
- [ ] A named face at each of the eight orientations gives an upright picture of that face, also from a converted photo.
- [ ] Up to 12 of the largest faces for each person, cut from the full-size photo with some space around them.
- [ ] A person with no marked face has none, and nothing is guessed.
- [ ] Without FFmpeg, a video has a plain tile, and that is said once.
- [ ] Deleting the thumbnails or faces and scanning makes them again.

## Context

R7, D25; Rules section 7.

## Subtasks

Written with the implementation plan, when the ticket is reached.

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
