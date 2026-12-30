---
id: 20261230-11-formulas-and-diagrams
title: Formulas and diagrams
type: feature
priority: medium
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-03-drawing-a-note-as-clean-html
- 20261230-04-the-bare-reader-and-the-speed-trial
subtasks: []
plan_status: done
---
## Description

**Formulas and diagrams** (D26).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] Formulas in a line and by themselves, and Mermaid diagrams, are drawn, in light and dark, also in a note that is shown in another.
- [x] One that cannot be read is shown as its text.
- [x] KaTeX and Mermaid are loaded only for a note that has some, from the box, under the page's policy, and ask nobody for anything.
- [x] Nothing in a formula or a diagram runs, loads or leads anywhere.
- [x] Both are named in `NOTICE`, with their licences beside them.

## Implementation plan

Status: done
Current task: 

The two are shipped as they are published (checked against the registry's checksums), but for KaTeX's older font formats. The page draws after the note is made; Mermaid's drawing is cleaned once more.

### T01: Shipped with the page

Files: caixa/obsidian/page/katex/, page/mermaid/, caixa/obsidian/reader.py, pyproject.toml, NOTICE; tests/test_obsidian_reader.py

Files in folders are copied to the box; package data; the licences.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_reader.py

- [x] done

### T02: Drawn

Files: caixa/obsidian/page/figures.js, page.js, core.js, index.html, reader.css; web/tests/e2e-obsidian-reader.test.ts

Formulas, diagrams, what cannot be read, hostile ones.

Verify: pnpm --dir web exec vitest run tests/e2e-obsidian-reader.test.ts

- [x] done

## Completion report

- **Outcome:** Formulas are drawn by KaTeX and diagrams by Mermaid, by day and by night, in notes shown in others too. What they cannot read stays as its text. Each is loaded for the first note that has some, from the box itself.
- **Files:** caixa/obsidian/page/figures.js, page/katex/, page/mermaid/, core pages, caixa/obsidian/reader.py, pyproject.toml, NOTICE, tests
- **Errors:** None. A test asked the page in a way that its policy forbids, which showed only now that a note takes longer; the test asks in another way.
- **Verify:** The browser tests of the reader 15 passed, hostile diagrams and formulas among them, under the page's policy, with no request outside the folder; reader tests 9, import, update and undo passed; the package that is built has the files; mypy 41 as before.

### Review

2026-12-30: Clean. Mermaid lives with the page's policy as it is, so that no exception is needed. Its drawing is cleaned once more by the page: no address, no script, no foreign style.

## Notes

Append-only running log. Each entry dated.
