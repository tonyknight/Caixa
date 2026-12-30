---
id: 20261230-17-documentation-speeds-and-the-final-check
title: Documentation, speeds and the final check
type: chore
priority: medium
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-01-the-rules-and-the-made-up-vaults
- 20261230-02-reading-a-note
- 20261230-03-drawing-a-note-as-clean-html
- 20261230-04-the-bare-reader-and-the-speed-trial
- 20261230-05-notes-in-the-master-database
- 20261230-06-import-from-a-folder
- 20261230-07-undo-reset-and-drawing-again
- 20261230-08-carrying-over-the-history-of-a-repository
- 20261230-09-update-from-a-repository
- 20261230-10-notes-in-notes-and-the-way-back
- 20261230-11-formulas-and-diagrams
- 20261230-12-finding-search-tags-and-the-calendar
- 20261230-13-earlier-versions-of-a-note
- 20261230-14-notes-on-the-pages-of-the-box
- 20261230-15-notes-on-the-pages-of-identities
- 20261230-16-obsidian-in-the-window
subtasks: []
plan_status: done
---
## Description

**Documentation, the speeds again, and the project's verify command** (R14).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] The README says what comes in from a vault, where it lies in the box, and what is needed (Git, for a repository only).
- [x] The guide *Collectors* has a part on Obsidian: both kinds of vaults, reading, updating, identities, undoing, what stays out.
- [x] Every speed of R14 is met, measured anew with 10,000 notes.
- [x] The project's verify command passes, but for the four older tests about scans and PDFs.

## Implementation plan

Status: done
Current task: 

Nothing new is built. What the documentation says is checked against the Rules and the program.

### T01: The README and the guide

Files: `README.md`, `docs/Documentation/Collector.md`

Rows, the box's folders, what a vault is, commands, Settings, limits.

Verify: the commands in the guide are run on the made-up vault

- [x] done

### T02: The speeds

Files: none

The reader, an import, updates, with 10,000 notes and 1,500 commits.

Verify: `SLOW=1 pnpm --dir web exec vitest run tests/e2e-obsidian-speed.test.ts`; `python -m pytest -q -m slow tests/test_obsidian_speed.py tests/test_obsidian_pages.py`

- [x] done

### T03: The final check

Files: what it finds

The whole suite of Python, of the window, and the types, side by side.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && pnpm --dir web test && python -m mypy --python-version 3.12 caixa`

- [x] done

## Completion report

- **Outcome:** The README says what comes in from a vault, where it lies and what is needed; the guide *Collectors* has a part *Notes from Obsidian*: both kinds of vaults, the commands, what stays out, dates, the reader, identities, looking after them, undoing. Every speed of R14 is met. The project's verify command passes, but for the four older tests about scans and PDFs that fail in this container.
- **Files:** `README.md`, `docs/Documentation/Collector.md`; what the final check found: `caixa/obsidian/importing.py`, `caixa/service.py`, `tests/test_audio_import.py`
- **Errors:** The whole suite found two things of ticket 16. Asking for the state of a box opened its database in a way that left a small companion file of SQLite lying beside it; now it is opened as the rest of the state is, and a box without notes is not read at all to see whether they must be drawn. An older test had a list of the sources that ask something first, and notes are one of them.
- **Verify:** The whole Python suite: 5709 passed, 6 failed: the four older ones, and the two above, which pass since (their files and neighbours run again: 11, 69, 27, 26, 16 passed). The window's unit tests 365, all 38 files of browser tests 186, mypy 41 as before. Speeds with 10,000 notes, in seconds: the reader opens in 0.07; a note in 0.02; titles 0.03 for each key; words 0.29 the first time, then 0.02; an import from a folder 14.9 with its test, from a repository with 1,500 commits 11.8; an update with nothing new 1.9, with five changed notes 9.3. The commands in the guide were run on the made-up vault.

### Review

2026-12-30: Clean. Safari, Firefox, a Mac and real vaults cannot be tried here: that is ticket 18.

## Notes

Append-only running log. Each entry dated.
