---
id: 20261224-18-what-caixa-will-use
title: "What Caixa will use"
type: feature
priority: medium
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ""
parent:
depends_on:
- 20261224-10-thumbnails-video-stills-and-face-pictures
- 20261224-15-smart-albums-and-albums
- 20261224-17-serving-and-making-albums
subtasks: []
---
## Description

The promises the second project builds on: a photo's lasting link, the face pictures, the people file
with its way back, and every command as a Python call.

## Acceptance criteria

- [ ] `index.html#photo=<fingerprint>` opens the photo from the folder and served, after an edit, a move, a rename and a rebuild; the first 16 characters are enough.
- [ ] `people.yaml` joins names into one person in the panel and in `person:`, shows the name to show, and links to their page; the way back is shown when it is given.
- [ ] Without `people.yaml` everything works as before.
- [ ] Import, scan, rebuild and the list of a person's photos and faces are Python calls with progress, cancelling, a workers setting and a result.
- [ ] A small program in the tests uses only these, as Caixa will.
- [ ] Each promise is written down in qfoto's own docs, with how a change to it would be versioned.

## Context

R14, D24 to D27.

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
