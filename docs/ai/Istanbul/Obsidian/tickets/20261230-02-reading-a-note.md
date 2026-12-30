---
id: 20261230-02-reading-a-note
title: Reading a note
type: feature
priority: high
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-01-the-rules-and-the-made-up-vaults
subtasks: []
plan_status: done
---
## Description

**Reading a note:** properties, tags, links, headings, dates, text (R2; D20 to D24).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] Every line of the tables in sections 2 to 6 of the Rules has a test that passes.
- [x] Every link of the small vault leads where its list says.
- [x] Properties are read for data only: references, objects and endless nesting are refused, and the note still comes in.
- [x] The hostile notes are read in seconds, and none stops the reading.
- [x] The four packages are declared, and `caixa doctor` knows them.

## Implementation plan

Status: done
Current task: 

One grammar of Markdown gives the pieces of a note, for reading here and for drawing in the next ticket: so a link is a link in both or in neither. Links are numbered in the note, and only later joined to the notes they lead to, since that needs the whole vault.

### T01: Properties and dates

Files: caixa/obsidian/__init__.py, properties.py, dates.py; tests/test_obsidian_dates.py, tests/test_obsidian_properties.py

YAML's events are built up by hand, without its objects and references. Daily notes by the vault's own format.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_dates.py tests/test_obsidian_properties.py

- [x] done

### T02: The grammar, and what a note says

Files: caixa/obsidian/grammar.py, reading.py; tests/test_obsidian_reading.py

Links, tags, comments, highlights, callouts, tasks, marks of blocks, on top of markdown-it-py.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_reading.py

- [x] done

### T03: Where links lead

Files: caixa/obsidian/links.py; tests/test_obsidian_links.py

Paths compared without regard to capitals and to how accents are encoded.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_links.py

- [x] done

### T04: The packages

Files: pyproject.toml, caixa/requirements.py, NOTICE

Declared where Caixa's others are.

Verify: python -m pytest -q tests/test_dependencies.py; python -m mypy --python-version 3.12 caixa

- [x] done

## Completion report

- **Outcome:** A note can be read: its properties, tags, links, headings, words, and the date it was written. Where a link leads is found as the Rules say. One grammar serves reading and, later, drawing.
- **Files:** caixa/obsidian/ (properties, dates, grammar, reading, links), caixa/requirements.py, pyproject.toml, NOTICE, the Rules, tests/test_obsidian_dates.py, test_obsidian_properties.py, test_obsidian_links.py, test_obsidian_reading.py
- **Errors:** None left. The Rules gained four things that were met on the way: links without quotes in properties, bare addresses of the internet, comments that never end, and notes that begin with a line across the page.
- **Verify:** 230 tests passed, the same with the oldest versions allowed of the four packages; mypy shows no new error (one was left when this ticket was first committed, and fixed in the commit after it). 1,000 notes are read in 0.47 seconds by one process.

### Review

2026-12-30: Clean. The tests of properties, dates and links were first run together with their code; those of the grammar were seen to fail before it.

## Notes

Append-only running log. Each entry dated.
