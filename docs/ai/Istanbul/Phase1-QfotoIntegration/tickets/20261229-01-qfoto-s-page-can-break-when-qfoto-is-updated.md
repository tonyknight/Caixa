---
id: 20261229-01-qfoto-s-page-can-break-when-qfoto-is-updated
title: qfoto's page can break when qfoto is updated while it is running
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

Fixes backlog bug Phase1-QfotoIntegration-b3.

The same fault as Phase1QAudio-b5, in tools/qfoto/src/qfoto/index.py (_write_page, _copy). The list of scripts in index.html comes from the program in memory (SCRIPTS), and the scripts beside it are copied from the disk. When qfoto is updated during a long import, the page it writes at the end can lack a new script that the others need. Found on 2026-12-29 by reading the code while the backlog was reviewed; not seen happen. Nothing in the library would be lost, and a scan with the new qfoto would make the page whole again. Suggested fix: the same as for Phase1QAudio-b5, in both tools at once.

## Acceptance criteria

- [x] When qfoto's files are replaced while it runs, all of the page it writes is of the version that runs.
- [x] The page is otherwise the same, byte for byte.

## Context

`index.py` (`FILES`), as in qaudio (Phase1QAudio-b5). The map of the world, 260 files and 4.5 MB, is still copied from the disk: it is
whole in itself, and `world.js` tells its versions apart.

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: The page's files are read at the start

- Files: `tools/qfoto/src/qfoto/index.py`, `tests/test_index.py`
- Verify: `python -m pytest -q tests` and `node --test tests/gallery/*.test.mjs tests/browser/*.test.mjs` in `tools/qfoto`

- [x] T01
- [x] done

## Completion report

- **Outcome:** qfoto reads the files of its page once, as it starts, so what it writes is of one version even when it is updated meanwhile.
- **Files:** tools/qfoto: index.py, tests/test_index.py
- **Errors:** None. The new test failed before the change: the fault was real, not only read in the code.
- **Verify:** qfoto: 639 tests and 124 page and browser tests pass, and mypy finds nothing. Caixa's whole suite: 4,292 pass; 4 fail that need OCR tools and failed before.

## Review

2026-12-29, in session. No critical, important or minor findings.

## Notes

Append-only running log. Each entry dated.
