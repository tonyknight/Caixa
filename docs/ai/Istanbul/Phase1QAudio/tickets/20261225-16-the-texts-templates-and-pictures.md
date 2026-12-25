---
id: 20261225-16-the-texts-templates-and-pictures
title: The texts, templates and pictures
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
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

- [x] `about.md` has the fields and headings of its Markdown template, and the page shows them through its HTML template.
- [x] What the owner wrote or changed stays, also after looking up again; `Notes` is never touched.
- [x] Text and pictures say where they are from and under which licence.
- [x] A vault's own templates are used instead.
- [x] *To check* can be gone through from the command.

## Context

Requirements: D26 to D29; R7, R9, R11.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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
- [x] done

### T03: On the page, through the HTML template
- Files: `src/qaudio/data/templates/{artist,album,show}.html`, `index.py`, `page/about.js`, `store.js`, `views.js`, `page.js`, `page.css`; `tests/test_index.py`, `tests/page/about.test.mjs`, `tests/browser/texts.test.mjs`
- Verify: `node --test 'tests/page/*.test.mjs'`, `node --test tests/browser/texts.test.mjs`, `pytest tests/test_index.py`
- [x] done

## Completion report

- **Outcome:** Each artist, album and show that something was found of has an `about.md`: its fields and headings come from a Markdown template, the page shows it through an HTML template, with credits for text and picture. What the owner changed or took out stays, also after `--again`; `Notes` is never written to. Artists have their picture, albums without a cover get one. A vault's own templates are used instead. All of it is read again by import, scan and rebuild.
- **Files:** `about.py`, `facts.py`, `describe.py`, `lookup/pictures.py`, `data/templates/`, `page/about.js`; changes in `covers.py`, `source.py`, `scan.py`, `importer.py`, `cli.py`, `telling.py`, `index.py`, `lookup/`, `store.js`, `views.js`, `page.css`, `1.sql`; Rules section 15, Schema.
- **Errors:** Albums lost a looked-up cover after a rebuild in a folder used where it lies; the link to a cover was lost when everything was asked again. Both corrected, with tests.
- **Verify:** `pytest` test_about, test_describe, test_lookup, test_covers, test_scan, test_rebuild, test_schema, test_documents, test_importer, test_texts: 81 passed; test_index, test_describe, test_documents: 20 passed; page tests 61, browser tests 49 passed; mypy clean.

## Review

2026-12-25. **Verdict: minors only.** Against D26 to D29, R7, R9, R11 and the acceptance criteria: met. Minor: the list *To check* is in the command, not on the page (the service may show it later). The pictures and texts of the real sources are untried, as the network here refuses them. Texts appear on the page when the whole look-up ends or is stopped, not one by one.

## Notes

Append-only running log. Each entry dated.
