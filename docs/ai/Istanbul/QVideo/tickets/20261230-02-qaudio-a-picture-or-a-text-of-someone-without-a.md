---
id: 20261230-02-qaudio-a-picture-or-a-text-of-someone-without-a
title: 'qaudio: a picture or a text of someone without a folder loses the part of
  the name before a slash'
type: bug
priority: low
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Fixes backlog bug QVideo-b2.

For an artist called One/Two that has no folder of its own (a guest, or a vault used in place), qaudio writes .qaudio/about/Two.jpg and Two.md. It is found again, but another artist called Two would take the same names. Cause: describe.py uses naming.file(name) without naming.inside(name).

## Acceptance criteria

- [x] A file in .qaudio/about/ about someone without a folder has their whole name, with the signs a disk refuses replaced as in the names of folders.
- [x] A picture that an earlier qaudio wrote under the short name is still theirs, and is nobody else’s when that one has a file of their own.

## Implementation plan

Status: done
Current task: 

The name of such a file is made as the name of a folder is.

### T01: The whole name

Files: tools/qaudio/src/qaudio/describe.py, tools/qaudio/tests/test_describe.py

naming.inside before naming.file, in one place for texts and pictures; a picture of the old name is looked for last.

Verify: python -m pytest -q tests/test_describe.py tests/test_photos.py tests/test_answered.py in tools/qaudio

- [x] done

## Completion report

- **Outcome:** A picture or a text of someone without a folder has their whole name: One-Two.jpg for One/Two. Before, a photo given to One/Two could end up with the artist Two. A picture that has the short name from before is still found, unless somebody has just that name.
- **Files:** tools/qaudio/src/qaudio/describe.py, tools/qaudio/docs (Rules), tools/qaudio/tests/test_photos.py
- **Errors:** None.
- **Verify:** Two new tests failed before and pass after; test_photos, test_describe, test_answered, test_texts, test_scan: 66 passed; mypy clean.

## Review

Clean.

## Notes

Append-only running log. Each entry dated.
