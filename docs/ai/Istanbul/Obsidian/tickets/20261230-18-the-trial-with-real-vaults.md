---
id: 20261230-18-the-trial-with-real-vaults
title: "The trial with real vaults"
type: chore
priority: medium
status: todo
created: 2026-12-30
updated: 2026-12-30
closed:
notes: ""
parent:
depends_on:
- 20261230-17-documentation-speeds-and-the-final-check
subtasks: []
---

## Description

**The maintainer's trial** with real vaults.

The numbers are those of the Requirements.

## Acceptance criteria

- [ ] A vault that is a Git repository comes in, and reads well.
- [ ] A vault that is none comes in, and reads well.
- [ ] After a commit in the vault, *Update* brings the box in step: a changed note, a removed one, a moved folder.
- [ ] What reads otherwise than in Obsidian is written down here, and settled.

## Context

For the maintainer, on their own computer. Nothing real goes into this repository: what is found is written down here without names or texts of the notes.

1. Take the branch `working`, run the install script again (notes need four small Python packages more), and start Caixa again.
2. *Import*, *Obsidian*, and the vault's folder. The preview says what comes in and what stays out, before anything is written.
3. Look at the reader, from the folder too (`Obsidian/index.html`), in Safari:
   - Do the links lead where they do in Obsidian, above all where several notes have one name?
   - Are the dates right? If your notes use another property for theirs, it is added (Rules, section 5).
   - Do callouts, tables, formulas and diagrams look right, in light and dark?
4. Write something in Obsidian, commit it, and use *Update* in *Settings*, under *Obsidian*.
5. An identity that notes link to by name: are the notes on their page?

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
