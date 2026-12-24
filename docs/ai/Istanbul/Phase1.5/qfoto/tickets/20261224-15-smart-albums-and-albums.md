---
id: 20261224-15-smart-albums-and-albums
title: "Smart albums and albums"
type: feature
priority: medium
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ""
parent:
depends_on:
- 20261224-13-the-left-panel-the-search-box-and-the-address
subtasks: []
---
## Description

Smart albums, a name and a query, first in the left panel; ordinary albums under them; and the
readable file that keeps both. Making and changing them in the gallery is ticket 17.

## Acceptance criteria

- [ ] A smart album opened from the folder shows what its query finds now.
- [ ] `albums.yaml` is written after each change, holds one readable entry for each, and brings all of them back after `rebuild`.
- [ ] Albums keep their photos through edits, renames, moves and a rebuild.
- [ ] Folders of albums and smart albums, in their order.
- [ ] The counts of 30 smart albums at 200,000 photos never hold up the gallery.
- [ ] `album:` finds an album's photos.

## Context

R10, D8, D19; Schema sections 4.2 and 5.10.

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
