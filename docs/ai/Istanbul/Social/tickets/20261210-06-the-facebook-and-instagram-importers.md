---
id: 20261210-06-the-facebook-and-instagram-importers
title: "The Facebook and Instagram importers"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: [20261210-02-migration-10-the-social-tables-and-found-name, 20261210-05-filing-pictures-and-videos]
subtasks: []
---

## Description

The Facebook and Instagram importers (R4, R5): store and re-import (D5), preview with what is
left out and why, progress, cancel, undo, the Import messages option (D9), the command line.

## Acceptance criteria

- [ ] `facebook` and `instagram` are registered collectors, named Facebook and Instagram, with how to export, inputs file/folder/zip, and Import messages (on by default).
- [ ] Preview counts posts kept, pictures, videos, albums, stories, friends or followers, each left-out kind, message threads when Import messages is on, and how many are new on a re-import.
- [ ] Run stores posts, pictures and videos as items with their social rows; captions are searchable through `items_fts`; progress reports reading, filing, storing, people, pages, messages; cancel stops cleanly.
- [ ] Import again adds nothing; the newer export adds two posts and updates one caption.
- [ ] Undo removes the import's rows and files (and its messages, when that part ran), leaving the box as before.
- [ ] With Import messages on, the threads are imported as by the Messenger and Instagram importer; off, none.
- [ ] `caixa import facebook <path>` and `caixa import instagram <path>` work like the window's import.
- [ ] The box README describes `Social/`.

## Context

R4, R5, D5, D9. `caixa/collectors/base.py`, `registry.py`, `chattr.py` (`Messenger`, `_Meta`), `pdfImport.py` (a Caixa-side collector to follow), `caixa/undo.py`, `caixa/cli.py`, `caixa/box.py` (README).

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
