---
id: 20261229-16-people-and-subjects
title: People and subjects
type: feature
priority: high
status: done
created: 2026-12-29
updated: 2026-12-29
closed: 2026-12-29
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

The tags of home videos: a person or a subject, asked once, each with a page.

## Acceptance criteria

- [x] A tag in a name is asked about once; until then it is shown and found as a tag.
- [x] The answers are in `.qvideo/tags.yaml`, which can be written by hand.
- [x] A person and a subject have a page each, by year.
- [x] A people file, written by another program, gives names, other names, links and the way back.

## Context

Requirements: D23 to D25, D34; R9.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

Tags are read, kept and searched since tickets 7 to 11. A tag in a name still has nobody who says what it is. What is added: the answers, the people file, the pages of a person and a subject, and the question itself. No file is read again for an answer: every spelling is in the database, and which tag it belongs to is worked out from there. That something is no tag at all is a third kind, `none`; the page never sees it.

### T01: What the owner and another program say

Files: `tools/qvideo/src/qvideo/tags.py`; `tools/qvideo/tests/test_tags.py`

`tags.yaml` and `people.json` are read, checked with the place of a fault, and joined: the owner says what something is, the program how a person is called and which page is theirs. An answer is added and written.

Verify: python -m pytest -q tests/test_tags.py

- [x] done

### T02: Followed at an import, a scan and a rebuild

Files: `follow.py`, `rows.py`, `scan.py`, `index.py`, `data/schema/1.sql`, `telling.py`; `tests/test_tags.py`

Spellings that are one become one tag; only the videos that this concerns are written anew for the page; other names are found too, those of artists as well.

Verify: python -m pytest -q tests/test_tags.py tests/test_scan.py tests/test_index.py tests/test_rebuild.py tests/test_undo.py

- [x] done

### T03: Their pages

Files: `page/views.js`, `page.js`, `store.js`, `search.js`, `values.js`, `suggest.js`, `about.js`, `page.css`; `tests/browser/people.test.mjs`, `tests/page/`

People and Subjects on the left, a page for each with the videos by year, *What needs an answer*, links and the way back.

Verify: node --test tests/browser/people.test.mjs tests/page/*.test.mjs

- [x] done

### T04: The question

Files: `cli.py`, `telling.py`; `tests/test_tags.py`, `docs/`

`qvideo tags` asks about each once: a person, a subject, no tag, or the same as another. An import and a scan say how many wait.

Verify: python -m pytest -q tests/test_tags.py tests/test_cli.py

- [x] done

## Completion report

- **Outcome:** A tag in a file name is shown and found as a tag until somebody says what it is. qvideo tags goes through those that wait, once each, and writes .qvideo/tags.yaml, which can be written by hand as well. people.json, written by another program, gives names, other names, a page for each and the way back. Both are followed at the next import, scan or rebuild without a file being read again, and what was made one can be two again. People, subjects and unanswered tags have a page each by year; What needs an answer lists new tags and videos without a date. People are found by any of their names.
- **Files:** src/qvideo/tags.py (new), follow.py, rows.py, scan.py, importer.py, undo.py, index.py, telling.py, cli.py, data/schema/1.sql; page/views.js, page.js, store.js, search.js, values.js, suggest.js, about.js, dashboard.js, grid.js, core.js, page.css; Rules section 7 and the Schema; tests/test_tags.py and tests/browser/people.test.mjs (new).
- **Errors:** The first page of an entertainment vault broke while this was made, as it has no days; the older dashboard tests found it, and it was fixed. A long path in the line with the command ran out of a phone screen; fixed.
- **Verify:** pytest of tags, scan, index, rebuild, undo, importer, cli, schema, names, documents and words: 115 passed. Page tests: 59 passed. Browser tests: 28 (people, home, side, dashboard, search, page), 10 (about, artist, lists) and 22 (player, queue, keys, carry, stars) passed. mypy: no issues in 62 files. Looked at by day, by night and on a phone. The whole Python suite was not run for this ticket.

## Review

Clean. Whose answer counts is as in D23 and D24: the owner says what a tag is, the other program how a person is called. No file name is changed (D25). Links from people.json are web addresses or paths within the vault or around it, never a script.

## Notes

Append-only running log. Each entry dated.
