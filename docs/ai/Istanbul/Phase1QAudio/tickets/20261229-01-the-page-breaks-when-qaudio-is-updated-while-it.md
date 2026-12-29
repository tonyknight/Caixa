---
id: 20261229-01-the-page-breaks-when-qaudio-is-updated-while-it
title: The page breaks when qaudio is updated while it is running
type: bug
priority: medium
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

Fixes backlog bug Phase1QAudio-b5.

qaudio, pages.py. A look-up can run for hours. When qaudio is updated meanwhile (git pull in an editable install), the program in memory goes on writing the page: the list of scripts in index.html is the old one, from memory, while the scripts beside it are copied from the disk and are the new ones. A new script that the others need is then not in the page. Seen: 'qaudio.dashboard is not a function' on the first page, where everyone's pictures are; with an older one still running, 'qaudio.takesPhoto is not a function' on Artists too. To see it: start a look-up with 0861716, put the src of f7e1bd2 in its place while it runs, let it end, open index.html. Nothing in the vault is lost; a scan with the new qaudio makes the page whole again. Expected: a running qaudio writes a page whose parts belong together, whatever happens to its files on the disk.

## Acceptance criteria

- [x] When qaudio's files are replaced while it runs, all of the page it writes is of the version that runs: scripts, styles, `index.html` and the templates.
- [x] The page is otherwise the same, byte for byte, and an earlier version's files are still removed.

## Context

`pages.py` (`FILES`), `about.py` (`TEMPLATES`). They are read as qaudio starts: 40 files, 0.4 MB. The same fault in qfoto is
Phase1-QfotoIntegration-b3, put right with a ticket of its own.

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: The page's files are read at the start

- Files: `tools/qaudio/src/qaudio/pages.py`, `about.py`, `tests/test_index.py`
- Verify: `python -m pytest -q` and `node --test tests/page/*.test.mjs tests/browser/*.test.mjs` in `tools/qaudio`

- [x] T01
- [x] done

## Completion report

- **Outcome:** qaudio reads the files of its page once, as it starts, so what it writes is of one version even when it is updated meanwhile.
- **Files:** tools/qaudio: pages.py, about.py, tests/test_index.py
- **Errors:** None. The new test failed before the change just as reported.
- **Verify:** qaudio: 693 tests, 126 browser tests and 76 page tests pass, and mypy finds nothing. Caixa's whole suite: 4,292 pass; 4 fail that need OCR tools and failed before.

## Review

2026-12-29, in session. No critical, important or minor findings.

## Notes

Append-only running log. Each entry dated.
