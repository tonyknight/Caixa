---
id: 20261230-14-notes-on-the-pages-of-the-box
title: Notes on the pages of the box
type: feature
priority: medium
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-06-import-from-a-folder
subtasks: []
plan_status: done
---
## Description

**The box's own pages:** left bar, dashboard, years, find box, search, README (R12; D35).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] The left bar has a group Obsidian with each vault and how many notes it has, and each leads to the reader at that vault
- [x] The dashboard has one card for all vaults, with the years its notes were written in; it and Across the years leave out the notes whose day is only that of their file
- [x] The find box finds each note by its title and its other names, with the vault and folder it is in; two notes of one name can be told apart
- [x] With Caixa running, the search finds the words in notes, apart from messages and mail, and each result leads to its note
- [x] The README of a box speaks of the notes: of a new box from the start, of an older one from the first import on, and no longer when that is undone
- [x] A box with notes and nothing else has the whole first page; undone, nothing is left of it
- [x] The first page is drawn again after every import of notes, and after an undo

## Implementation plan

Status: done
Current task: 

The facts come from Caixa's own database, not from the reader's files. As the other sources: `caixa/obsidian/pages.py` gives the left bar, the card and the rows of the find box; the service draws the index again.

### T01: The left bar, the card, the years, a box with notes alone

Files: `caixa/obsidian/pages.py` (new), `caixa/obsidian/__init__.py` (`there`), `caixa/documents/view.py`, `caixa/dashboard.py`, `caixa/collectors/chattr.py`, `caixa/service.py`, `tools/chattr/src/chattr/templates/index.html`, `tests/test_obsidian_pages.py` (new)

The group and the source from the database; the index follows an import of notes; a colour of its own that differs from the other eight.

Verify: `python -m pytest -q tests/test_obsidian_pages.py`

- [x] done

### T02: The find box and the search for words

Files: `caixa/obsidian/pages.py`, `caixa/textsearch.py`, `caixa/service.py`, `tools/chattr/src/chattr/find.py`, `templates/find.js`, `web/tests/e2e-obsidian-pages.test.ts` (new)

Rows of kind `note`; `search.text` says a note's title, and can be asked for notes only or for all but notes, so that ten thousand notes do not push the messages out.

Verify: `python -m pytest -q tests/test_obsidian_pages.py tools/chattr/tests/test_find.py`, `pnpm --dir web exec vitest run tests/e2e-obsidian-pages.test.ts`

- [x] done

### T03: The README

Files: `caixa/box.py`, `caixa/obsidian/__init__.py`, `caixa/obsidian/importing.py`, `caixa/obsidian/undo.py`, `caixa/photos/__init__.py`, `caixa/audio/__init__.py`, `caixa/video/__init__.py`

A paragraph about the notes, told and untold as those of the photos.

Verify: `python -m pytest -q tests/test_obsidian_pages.py tests/test_obsidian_undo.py tests/test_box.py`

- [x] done

## Completion report

- **Outcome:** The box's first page has a group Obsidian with each vault, one card for all of them with the years the notes were written in, and notes in Across the years. The find box finds a note by its title and its other names, and says its vault, folder and day. With Caixa running, words in notes are found apart from those in messages. The README speaks of the notes. A box with notes alone has the whole first page.
- **Files:** caixa/obsidian/pages.py (new), __init__.py, store.py, importing.py, undo.py, caixa/dashboard.py, documents/view.py, collectors/chattr.py, service.py, textsearch.py, box.py, readme.py, photos, audio and video (order in the README), tools/chattr find.py, find.js, index.html, tests/test_obsidian_pages.py and web/tests/e2e-obsidian-pages.test.ts (new), tests/fixtures/note_box.py
- **Errors:** None.
- **Verify:** Pages of the notes 10 passed, and the slow one: 10,000 notes are ready for the page in under 2 seconds. Neighbours (import, undo, update, repository, search, protocol, dashboard, audio, video, photos, social): 240 passed. Browser: first page 3, find box and box scripts 9 passed. mypy 41 as before. Pictures looked at.

### Review

2026-12-30: Clean. A note whose day only its file says is counted and not dated. Of a date known by its month only the month is said. The colour differs from the other eight, also for colour-blind eyes.

## Notes

Append-only running log. Each entry dated.
