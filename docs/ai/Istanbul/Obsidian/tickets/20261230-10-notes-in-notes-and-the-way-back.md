---
id: 20261230-10-notes-in-notes-and-the-way-back
title: Notes in notes and the way back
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

**Notes in notes, and the way back:** which notes link here, headings, properties, notes never written (D29, D31).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] A note, a section or a block that is shown in a note stands there, with its name, and its own links work. Three deep, and none shows itself; then a link stands in its place.
- [x] Beside a note are its headings, its properties, when it was written and changed, and every note that links to it, with the line in which it does.
- [x] Links in properties lead where links in the text do.
- [x] On a phone all of it comes one after the other, and the folders fold away.
- [x] Nothing of a hostile note runs there either.

## Implementation plan

Status: done
Current task: 

The page puts a shown note in the place of its link, out of the same pieces, before the note is shown, so that coming back finds its place. The data get the properties as they are to be read.

### T01: Notes in notes

Files: caixa/obsidian/page/note.js, page.js, reader.css; tests/fixtures/note_vaults.py, note_reader.py; web/tests/e2e-obsidian-reader.test.ts

Whole notes, sections, blocks; the limits; footnotes and places inside.

Verify: pnpm --dir web exec vitest run tests/e2e-obsidian-reader.test.ts

- [x] done

### T02: Beside a note

Files: caixa/obsidian/reader.py, reading.py, page/beside.js, note.js, side.js, reader.css; tests/test_obsidian_reader.py

Headings, properties, dates, the way back; the width of a phone.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_reader.py; pnpm --dir web exec vitest run tests/e2e-obsidian-reader.test.ts

- [x] done

## Completion report

- **Outcome:** A note, a section or a block that is shown in another note stands in its place, three deep, and none shows itself. Beside a note are its headings, the notes that link to it with their lines, its properties, and its dates; links in properties lead on. On a phone these come after the note, and the folders fold away.
- **Files:** caixa/obsidian/page/note.js, beside.js, page.js, side.js, index.html, reader.css, caixa/obsidian/reader.py, reading.py, tests/fixtures/note_vaults.py, note_reader.py, tests/test_obsidian_reader.py, web/tests/e2e-obsidian-reader.test.ts
- **Errors:** None in the page; four expectations of the first test run were not what the page rightly shows.
- **Verify:** The browser tests of the reader 12 passed, the hostile vault with what is beside its notes among them; reading, drawing, reader, import, update and undo passed; mypy 41 as before. Pictures in light, dark and at a phone's width were looked at.

### Review

2026-12-30: Clean. One line of the Rules (section 7) got an addition of ours: after 200 notes shown in one, links stand in their place.

## Notes

Append-only running log. Each entry dated.
