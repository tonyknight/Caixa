---
id: 20261230-03-drawing-a-note-as-clean-html
title: Drawing a note as clean HTML
type: feature
priority: high
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-02-reading-a-note
subtasks: []
plan_status: done
---
## Description

**Drawing a note** as clean HTML (R3, R4; D4, D25, D27 to D29).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] Every line of the tables in sections 7 to 9 of the Rules has a test that passes.
- [x] Whatever a note says, only allowed tags, attributes and addresses are left in its HTML.
- [x] The HTML of a note does not depend on the other notes, so that a new note does not make others be drawn again for their links.

## Implementation plan

Status: done
Current task: 

The pieces from ticket 2 become HTML, and the whole of it is cleaned by nh3 at the end, so that nothing a note says gets past it. Links to notes keep only their number: the page joins them to where they lead.

### T01: Drawing, and cleaning

Files: caixa/obsidian/drawing.py, grammar.py; tests/test_obsidian_drawing.py

A renderer for the pieces, a list of what is allowed, and marks for the page: data-link, data-tag, data-place, data-task, data-callout.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_drawing.py; python -m mypy --python-version 3.12 caixa

- [x] done

## Completion report

- **Outcome:** A note is drawn as HTML that can do nothing but show it: line breaks, highlights with their colours, tasks, callouts, footnotes, tables, formulas and diagrams as their text, and names in place of what is not in the box.
- **Files:** caixa/obsidian/drawing.py, grammar.py, reading.py, tests/test_obsidian_drawing.py
- **Errors:** None.
- **Verify:** test_obsidian_drawing and test_obsidian_reading: 148 passed, the first seen to fail before the code; mypy 41 as before. 1,000 notes are drawn in 0.1 seconds.

### Review

2026-12-30: Clean. All hostile notes, the small vault and twenty large notes leave only tags, attributes, classes and addresses that are on the lists. That nothing runs in a browser is tested with the reader, in the next ticket.

## Notes

Append-only running log. Each entry dated.
