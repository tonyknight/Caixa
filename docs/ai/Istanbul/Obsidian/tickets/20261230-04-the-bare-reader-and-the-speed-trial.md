---
id: 20261230-04-the-bare-reader-and-the-speed-trial
title: The bare reader and the speed trial
type: feature
priority: high
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-03-drawing-a-note-as-clean-html
subtasks: []
plan_status: done
---
## Description

**The bare reader:** vaults, folders, a note, links, from the folder; and the speed trial (R5, R14; D2, D30).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] The small vault opens from the folder in a browser: folders, a note, links by click and by key, a heading of another note, Back, and the list of vaults when there are several.
- [x] A link to a note never written, to a file, and to the internet each look and behave as the Rules say.
- [x] All hostile notes are opened one after the other: nothing of theirs runs, and no request leaves the page.
- [x] For the large vault, from the folder: the reader opens in 1 second, a note in 0.1 seconds (0.3 when it is the first of its piece).

## Implementation plan

Status: done
Current task: 

A page opened from a folder can load scripts and nothing else, so the notes are handed over by scripts, in pieces of about half a megabyte. The index of a vault has what lists and links need; a piece has the notes themselves, where their links lead, and which notes link to them. A vault is written as a whole each time.

### T01: What is in a vault

Files: caixa/obsidian/vault.py; tests/test_obsidian_vault.py

The notes, what stays out, and the two settings.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_vault.py

- [x] done

### T02: Taking notes in, and the reader's data

Files: caixa/obsidian/taking.py, reader.py; tests/test_obsidian_reader.py

Read and drawn by several processes, joined over the whole vault, written in pieces.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_reader.py

- [x] done

### T03: The page

Files: caixa/obsidian/page/*; pyproject.toml; tests/fixtures/note_reader.py; web/tests/e2e-obsidian-reader.test.ts

Vaults, folders, a note and its links.

Verify: pnpm --dir web exec vitest run tests/e2e-obsidian-reader.test.ts

- [x] done

### T04: The speed trial

Files: web/tests/e2e-obsidian-speed.test.ts, tests/test_obsidian_speed.py

Slow tests, run when asked for.

Verify: SLOW=1 pnpm --dir web exec vitest run tests/e2e-obsidian-speed.test.ts; python -m pytest -q -m slow tests/test_obsidian_speed.py

- [x] done

## Completion report

- **Outcome:** The notes can be read from the folder, with nothing running: vaults, folders, a note, its links, headings and footnotes, and Back to where one was. The speed trial leaves much room.
- **Files:** caixa/obsidian/ (vault, taking, reader, files, page/), pyproject.toml, tests/fixtures/note_reader.py, tests/test_obsidian_vault.py, test_obsidian_reader.py, test_obsidian_speed.py, web/tests/e2e-obsidian-reader.test.ts, e2e-obsidian-speed.test.ts
- **Errors:** Links in properties moved the numbers of those in the text by some, seen in the first screenshot; fixed, with a test that holds the two together.
- **Verify:** Python 17 passed, 1 skipped (it needs a user who is not root); browser 7 passed; mypy 41 as before. With 10,000 notes, 35 MB: the reader opens in 0.06 seconds, a note in 0.02, also the first of its piece; all are read and drawn in 2.8 seconds and written in 0.6.

### Review

2026-12-30: Clean. With the cleaning switched off, the hostile test fails, so it says something. Screenshots light, dark and of a phone were looked at. Left for ticket 10: on a phone the folders should fold away.

## Notes

Append-only running log. Each entry dated.
