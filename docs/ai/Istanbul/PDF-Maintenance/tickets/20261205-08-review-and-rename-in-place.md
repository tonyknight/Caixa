---
id: 20261205-08-review-and-rename-in-place
title: "Review and rename in place"
type: feature
priority: medium
status: todo
created: 2026-12-05
updated: 2026-12-05
closed:
notes: ""
parent:
depends_on: [20261205-07-library-analysis]
subtasks: []
---

## Description

Review and rename in place: a review table in the tab (current name, editable proposal, evidence, confidence; Accept, Edit, Skip, Accept all confident), the PDF opened over the page through a read-only route, `library.rename` and `library.undo`. Requirements R11, R12.

## Acceptance criteria

- [ ] `library.rename` renames in place: same folder only, never overwrites (` (2)`), refuses a changed hash, records old and new names
- [ ] `library.undo` renames back while the file still has the new name and the recorded hash
- [ ] A file outside the scanned folder, or not in the sidecar, is refused
- [ ] The file route serves only files the sidecar lists under the scanned folder, same-origin; anything else is 404
- [ ] The review table works in the browser (Playwright) with the synthetic leftovers; read-only shows no rename buttons

## Context

Requirements R11, R12; `caixa/web.py` (box file serving, `_from_elsewhere`), `document.js` overlay, the Maintenance tab (ticket 04).

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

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
