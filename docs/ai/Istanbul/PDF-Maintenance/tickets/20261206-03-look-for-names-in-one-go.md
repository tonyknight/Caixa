---
id: 20261206-03-look-for-names-in-one-go
title: "Look for names in one go"
type: feature
priority: medium
status: todo
created: 2026-12-06
updated: 2026-12-06
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

`library.look` scans a folder and proposes names for its leftovers in one job; proposals are grouped `ready`, `partial` or `none`; the PDF's own properties join the evidence, weakly. Requirements R21, R22, D8.

## Acceptance criteria

- [ ] One job scans, then proposes with the Workers setting, the chosen model and OCR for scans
- [ ] `library.proposals` gives each proposal a group (`ready`: date and author; `partial`; `none`)
- [ ] An Author property naming an identity counts as an author; a creation date is used only when nothing else gives one, is labelled, and is never confident
- [ ] Command and protocol list

## Context

Requirements R16-R24 and D5-D9 (amended 2026-12-06); the plan approved 2026-12-06; the tickets 20261205-01 to 09 it builds on.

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
