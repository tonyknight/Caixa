---
id: 20261227-01-a-qfoto-library-that-is-refused-for-want-of-room
title: A qfoto library that is refused for want of room is not said to be recognised
type: bug
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Fixes backlog bug Phase1-QfotoIntegration-b2.

Reported by the maintainer on 2026-12-25 with a library of 93 GB and 70 GB free. The preview says only 'These photos cannot be imported: There is not enough room for .../Photos: 93,341,084,539 bytes are needed and 70,639,931,392 are free.' The library was recognised (that check is only made for a whole library), but the reason comes before the words that say so, and nothing says that Move, on the same disk, needs no more room because the folder itself is renamed. Files: _preview_whole in caixa/collectors/photos.py, copy_library in tools/qfoto/src/qfoto/copying.py. Suggested fix: say first that the folder is a qfoto library, give the sizes in GB, and, when the library and the box are on one disk, name the Move option as the way that takes no more room; the start of the import has the same words.

## Acceptance criteria

- [x] Without room the preview still says first that the folder is a qfoto library and what comes with it, and then why it cannot come
- [x] Sizes are in GB (or MB), for the library and for what is free
- [x] When both are on one disk, it says that to move the library into the box needs no room; when they are not, or Move is chosen, it does not
- [x] An import that is started all the same says it in the same way, and nothing is written

## Context

Audio has had this from the start (`Preview.blocked`, `copy_vault` of qaudio): photos get the same. The maintainer asked for the
fix on 2026-12-27.

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: A dry run tells of the room, and Caixa says it

- [x] T01
- **Files:** `tools/qfoto/src/qfoto/copying.py`, `files.py`, `interview.py`, `tools/qfoto/docs/Using qfoto from another program.md`, `tools/qfoto/tests/test_copying.py`; `caixa/collectors/photos.py`, `docs/Documentation/Collector.md`, `tests/test_photos_library.py`
- **Verify:** `python -m pytest -q tools/qfoto/tests/test_copying.py tools/qfoto/tests/test_interview.py tests/test_photos_library.py tests/test_photos_import.py tests/test_photos_undo.py`
- [x] done
## Completion report

- **Outcome:** Without room for a copy, the preview still says that the folder is a qfoto library, how many photos it has and what comes with it, and then why it cannot come: how much it needs and how much is free, in GB. When library and box are on the same disk it adds that to move it into the box needs no room. An import started all the same is refused in the same way, and nothing is written.
- **Files:** In qfoto: copying.py (a dry run tells `needed` and `free`, and no longer fails for want of room), files.py and interview.py (sizes in words, in one place), the guide for other programs, test_copying.py. In Caixa: caixa/collectors/photos.py, docs/Documentation/Collector.md, tests/test_photos_library.py.
- **Errors:** None.
- **Verify:** Both new tests failed before the change with the message that was reported, and pass after it. All tests of qfoto and of photos in the box: 733 passed. Types: no new errors. Looked at in the window, with a made-up library, 93.3 GB pretended and 70.6 GB free.

## Review

2026-12-27: clean.

## Notes

Append-only running log. Each entry dated.
