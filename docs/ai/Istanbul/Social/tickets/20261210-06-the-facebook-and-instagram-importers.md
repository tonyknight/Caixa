---
id: 20261210-06-the-facebook-and-instagram-importers
title: The Facebook and Instagram importers
type: feature
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on:
- 20261210-02-migration-10-the-social-tables-and-found-name
- 20261210-05-filing-pictures-and-videos
subtasks: []
plan_status: in-progress
current_task: T02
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

Status: in-progress
Current task: T02

### T01: Storing an export
Files: `caixa/social/store.py` (new: `known_files` and `known_folders` (what earlier imports filed, for filing again); `store`: each post, picture and video as an item (`facebook:post:<id>`, `…:photo:<id>`, `…:video:<id>`; a caption is the post's text, so full-text search finds it), its social row, the albums, the posts' pictures in order, the connections; a picture already in the box under another id is linked, not added; an edited caption updates its item (version + 1, change logged); counts of what was new, changed and unchanged; tags kept on the post's metadata for the people ticket), `tests/test_social_store.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_store.py tests/test_social_schema.py`
- [x] done

### T02: The importers
Files: `caixa/collectors/social.py` (new: `facebook` and `instagram`, named Facebook and Instagram, inputs file/folder/zip (a folder of a split export's zips too), how to export, options Import messages (on) and Workers; `preview`: what would be kept, left out and why, new on a re-import, threads when messages are on, notes; `run`: read, file (workers), store as one import, then the Messenger and Instagram importer on the same export when messages are on), `caixa/collectors/registry.py` and `pyproject.toml` (registered), `caixa/box.py` (the box README: `Social/`), `tests/test_social_import.py` (new: through the service and the command line: import, import again, the newer export, undo, messages on and off, cancel).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_import.py tests/test_social_store.py tests/test_collector_contract.py tests/test_undo.py`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
