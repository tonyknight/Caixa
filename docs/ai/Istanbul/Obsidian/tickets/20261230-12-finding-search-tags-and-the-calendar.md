---
id: 20261230-12-finding-search-tags-and-the-calendar
title: 'Finding: search, tags and the calendar'
type: feature
priority: medium
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-04-the-bare-reader-and-the-speed-trial
subtasks: []
plan_status: done
---
## Description

**Finding:** search, tags, the calendar (D32).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] Titles and aliases are found while typing, then the words of the notes, each with the lines that have them.
- [x] `"in quotes"`, `tag:boat`, `folder:Projects` and `year:2020-2023` narrow it, together or alone; accents and capitals do not matter.
- [x] All tags are listed with their numbers, those within others under them, and each leads to its notes; so do the tags in and above a note.
- [x] A calendar shows the days that have a daily note, and leads to them.
- [x] It works with the keyboard, on a phone, by day and by night, and coming back leads to where one was.
- [x] Titles in 0.05 seconds for each key; words in 1 second the first time, then 0.1, with 10,000 notes (R14).

## Implementation plan

Status: done
Current task: 

What finds and lists is in the page alone; Python adds only which notes are daily ones. The words are taken from the text of the notes as it is drawn, at the first search.

### T01: The days of daily notes

Files: caixa/obsidian/reader.py, importing.py; tests/test_obsidian_reader.py

`daily` in the index, by the vault's own form.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_reader.py

- [x] done

### T02: Search

Files: caixa/obsidian/page/find.js, vault.js, page.js, side.js, core.js, beside.js, reader.css; web/tests/e2e-obsidian-reader.test.ts

The box, what it reads, what it finds, the keyboard, coming back.

Verify: pnpm --dir web exec vitest run tests/e2e-obsidian-reader.test.ts

- [x] done

### T03: Tags and the calendar

Files: caixa/obsidian/page/lists.js, note.js

The list of tags, the years and their months.

Verify: pnpm --dir web exec vitest run tests/e2e-obsidian-reader.test.ts

- [x] done

### T04: The speeds

Files: web/tests/e2e-obsidian-speed.test.ts

Titles, words the first time and after.

Verify: SLOW=1 pnpm --dir web exec vitest run tests/e2e-obsidian-speed.test.ts

- [x] done

## Completion report

- **Outcome:** A search box finds titles and other names while one types, and the words of the notes right after, each with its lines. Quotes, tag:, folder: and year: narrow it, and #boat is a tag too. All tags are listed with their numbers, and the calendar shows the days that have a daily note.
- **Files:** caixa/obsidian/page/find.js, lists.js (new), core.js, vault.js, side.js, note.js, beside.js, page.js, index.html, reader.css, caixa/obsidian/reader.py, importing.py, tests/test_obsidian_reader.py, web/tests/e2e-obsidian-find.test.ts, e2e-obsidian-support.ts (new), e2e-obsidian-reader.test.ts, e2e-obsidian-speed.test.ts
- **Errors:** The first key took 0.09 seconds, because the notes were read at the same time: what is found by its name is now shown first.
- **Verify:** Browser: finding 9 passed, reader 15 passed, with nothing asked for outside the folder and nothing hostile run; reader tests 10, import, update and undo passed; mypy 41 as before. With 10,000 notes: titles 0.036 seconds for the first key, words 0.35 the first time and 0.02 after; opening and notes as before.

### Review

2026-12-30: Clean. Ours: where a tag or a folder does not exist, those with the letters in their names are offered; the week begins with the day that is usual where the reader lives.

## Notes

Append-only running log. Each entry dated.
