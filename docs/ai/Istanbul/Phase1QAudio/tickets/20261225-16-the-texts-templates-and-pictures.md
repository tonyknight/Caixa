---
id: 20261225-16-the-texts-templates-and-pictures
title: The texts, templates and pictures
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-12-the-artist-s-and-the-album-s-page-and-the-whole
- 20261225-15-the-sources-and-the-matching
subtasks: []
---
## Description

`about.md`, the two templates of each kind, pictures with their credit, and the list *To check*.

## Acceptance criteria

- [ ] `about.md` has the fields and headings of its Markdown template, and the page shows them through its HTML template.
- [ ] What the owner wrote or changed stays, also after looking up again; `Notes` is never touched.
- [ ] Text and pictures say where they are from and under which licence.
- [ ] A vault's own templates are used instead.
- [ ] *To check* can be gone through from the command.

## Context

Requirements: D26 to D29; R7, R9, R11.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

`about.py` knows the file: its Markdown template, its fields, text and notes, and how a new answer goes into a file that a person may have changed. What qaudio
wrote the last time stands in `found/` under `written`; what is still like that is qaudio's, everything else is the owner's and stays. Lines are kept as they
are, with comments and order. `facts.py` makes the values of the template from what the sources said. `describe.py` puts the files and pictures where they
belong, and reads them again after an import, a scan and a rebuild. The page gets the fields, and text and notes as HTML, in pieces that are loaded when they
are looked at, and fills the HTML template with them: an element with `data-show`, `data-link` or `data-if` whose field has no value is left out.

### T01: about.md, and what the owner changed in it
- Files: `src/qaudio/about.py`, `src/qaudio/facts.py`, `src/qaudio/data/templates/{artist,album,show}.md`; `tests/test_about.py`
- Verify: `pytest tests/test_about.py`
- [x] done

### T02: Files and pictures in the vault, written and read again
- Files: `src/qaudio/describe.py`, `1.sql` (`cx_portrait`), `covers.py`, `source.py`, `scan.py`, `importer.py`, `rebuild.py`, `cli.py`, `lookup/`; Rules section 15, Schema; `tests/test_describe.py`
- Verify: `pytest tests/test_describe.py tests/test_lookup.py tests/test_covers.py tests/test_scan.py tests/test_rebuild.py tests/test_schema.py tests/test_documents.py`
- [ ] done

### T03: On the page, through the HTML template
- Files: `src/qaudio/data/templates/{artist,album,show}.html`, `index.py`, `page/about.js`, `store.js`, `views.js`, `page.js`, `page.css`; `tests/test_index.py`, `tests/page/about.test.mjs`, `tests/browser/texts.test.mjs`
- Verify: `node --test 'tests/page/*.test.mjs'`, `node --test tests/browser/texts.test.mjs`, `pytest tests/test_index.py`
- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
