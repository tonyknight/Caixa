---
id: 20261224-17-serving-and-making-albums
title: "Serving, and making albums"
type: feature
priority: medium
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ""
parent:
depends_on:
- 20261224-14-the-metadata-panel-and-the-detail-view
- 20261224-15-smart-albums-and-albums
subtasks: []
---
## Description

`qfoto serve`: the same gallery, on this computer only, with what a folder cannot do: making and
changing smart albums and albums.

## Acceptance criteria

- [ ] It listens on this computer's own address only, and refuses requests made for another name or by another site.
- [ ] Nothing outside the Master Folder is served, by any path; the database and logs are not served.
- [ ] No script runs but qfoto's own.
- [ ] The current query is saved as a smart album, renamed, changed, moved and removed; an album is made and photos put in and taken out.
- [ ] From the folder and with `--read-only`, none of that is offered, and all albums work.
- [ ] Videos can be moved through.

## Context

R13, R10, D22.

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
