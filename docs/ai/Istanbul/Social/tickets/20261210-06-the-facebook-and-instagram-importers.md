---
id: 20261210-06-the-facebook-and-instagram-importers
title: The Facebook and Instagram importers
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: 'Facebook and Instagram importers: preview, run, store, messages, undo, CLI'
parent:
depends_on:
- 20261210-02-migration-10-the-social-tables-and-found-name
- 20261210-05-filing-pictures-and-videos
subtasks: []
plan_status: done
---
## Description

The Facebook and Instagram importers (R4, R5): store and re-import (D5), preview with what is
left out and why, progress, cancel, undo, the Import messages option (D9), the command line.

## Acceptance criteria

- [x] `facebook` and `instagram` are registered collectors, named Facebook and Instagram, with how to export, inputs file/folder/zip, and Import messages (on by default).
- [x] Preview counts posts kept, pictures, videos, albums, stories, friends or followers, each left-out kind, message threads when Import messages is on, and how many are new on a re-import.
- [x] Run stores posts, pictures and videos as items with their social rows; captions are searchable through `items_fts`; progress reports reading, filing, storing, people, pages, messages; cancel stops cleanly.
- [x] Import again adds nothing; the newer export adds two posts and updates one caption.
- [x] Undo removes the import's rows and files (and its messages, when that part ran), leaving the box as before.
- [x] With Import messages on, the threads are imported as by the Messenger and Instagram importer; off, none.
- [x] `caixa import facebook <path>` and `caixa import instagram <path>` work like the window's import.
- [x] The box README describes `Social/`.

## Context

R4, R5, D5, D9. `caixa/collectors/base.py`, `registry.py`, `chattr.py` (`Messenger`, `_Meta`), `pdfImport.py` (a Caixa-side collector to follow), `caixa/undo.py`, `caixa/cli.py`, `caixa/box.py` (README).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: Storing an export
Files: `caixa/social/store.py` (new: `known_files` and `known_folders` (what earlier imports filed, for filing again); `store`: each post, picture and video as an item (`facebook:post:<id>`, `…:photo:<id>`, `…:video:<id>`; a caption is the post's text, so full-text search finds it), its social row, the albums, the posts' pictures in order, the connections; a picture already in the box under another id is linked, not added; an edited caption updates its item (version + 1, change logged); counts of what was new, changed and unchanged; tags kept on the post's metadata for the people ticket), `tests/test_social_store.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_store.py tests/test_social_schema.py`
- [x] done

### T02: The importers
Files: `caixa/collectors/social.py` (new: `facebook` and `instagram`, named Facebook and Instagram, inputs file/folder/zip (a folder of a split export's zips too), how to export, options Import messages (on) and Workers; `preview`: what would be kept, left out and why, new on a re-import, threads when messages are on, notes; `run`: read, file (workers), store as one import, then the Messenger and Instagram importer on the same export when messages are on), `caixa/collectors/registry.py` and `pyproject.toml` (registered), `caixa/box.py` (the box README: `Social/`), `tests/test_social_import.py` (new: through the service and the command line: import, import again, the newer export, undo, messages on and off, cancel).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_import.py tests/test_social_store.py tests/test_collector_contract.py tests/test_undo.py`
- [x] done

## Completion report

- **Outcome:** **Facebook** and **Instagram** importers, in the window and on the command line (`caixa import facebook <zip|folder>`). A preview says what would be kept (posts, pictures, videos, albums, stories), what is left out and why, what is new on a re-import, the friends or followers and the message threads; a run reads, files on the workers, stores everything as one import (`caixa/social/store.py`: posts, pictures and videos as items, captions searchable), then imports the messages with the existing Messenger and Instagram importer unless **Import messages** is off. Importing again adds nothing; the newer export adds 4 items and updates the edited caption. Undo (the box's own snapshot) leaves the box exactly as before. Cancelling during filing stores nothing and leaves nothing staged.
- **Files:** `caixa/social/store.py`, `caixa/collectors/social.py` (new); `caixa/collectors/registry.py`, `pyproject.toml` (registered), `caixa/box.py` (README), `caixa/social/filing.py` (staged files cleared even when stopped); `tests/test_social_store.py` (5), `tests/test_social_import.py` (10), `tests/test_collector_contract.py` (two tests that list the built-in importers now include `social`: their intent is unchanged).
- **Errors:** The store test first expected 01:30 UTC for 21:30 at UTC-5 (it is 02:30), and posts took their offset from the machine's zone while pictures used the zone given to filing; `store` now takes the same zone. T02's tests all passed on the first run, so red was confirmed by running them without the importers (10 failed).
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_import.py tests/test_social_store.py tests/test_collector_contract.py tests/test_undo.py`: 61 passed; `tests/test_cli_commands.py tests/test_diagnostics.py tests/test_cli.py`: 33 passed. mypy: 41, unchanged.

## Review

2026-12-10, in session. **Verdict: clean, two minors.** Every acceptance criterion is tested through the service or the command line; commits follow the format; files are the plan's plus `caixa/social/filing.py` (a `finally`, found by the cancel test).

- *Minor:* changing `tests/test_collector_contract.py` was needed because the test lists the built-in importers by name; noted here as AGENTS asks for a changed test.
- *Minor:* the Social pages themselves are drawn by tickets 08–11; until then an import changes no page except when messages are imported (the Messenger import redraws the index).

## Notes

Append-only running log. Each entry dated.
