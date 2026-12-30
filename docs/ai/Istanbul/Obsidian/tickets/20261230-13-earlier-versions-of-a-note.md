---
id: 20261230-13-earlier-versions-of-a-note
title: Earlier versions of a note
type: feature
priority: medium
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-09-update-from-a-repository
subtasks: []
plan_status: done
---
## Description

**Earlier versions** (R13; D38).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] A note of a vault with a history says how many versions it had; when Caixa is running, their days are listed.
- [x] Each day shows the note as it was at its end, with its properties, and its links as they lead now; through renames too.
- [x] Only versions of notes are given out, cleaned as every note is, and nothing in the box or its repository changes.
- [x] It works in a box that is only read. When Caixa is not running, the page says what is needed.
- [x] The reader works when Caixa serves it, under a policy of its own that lets in its own scripts and nothing else.

## Implementation plan

Status: done
Current task: 

The days come from the history that the box keeps, read once for each commit the box is at. The page asks for them, and for a version, only when somebody wants to see them.

### T01: What a note was

Files: caixa/obsidian/earlier.py, reader.py (`lead`), service.py; tests/test_obsidian_earlier.py, tests/test_worker_protocol.py

`obsidian.versions` and `obsidian.version`, both only reading.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_earlier.py tests/test_worker_protocol.py

- [x] done

### T02: The page, served

Files: caixa/obsidian/served.py, caixa/web.py; tests/test_obsidian_earlier.py

Its policy.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_earlier.py

- [x] done

### T03: In the page

Files: caixa/obsidian/page/earlier.js, core.js, beside.js, note.js, page.js, vault.js; web/tests/e2e-obsidian-earlier.test.ts

The days beside the note, and the note as it was.

Verify: pnpm --dir web exec vitest run tests/e2e-obsidian-earlier.test.ts

- [x] done

## Completion report

- **Outcome:** A note of a vault with a history says how many versions it had. When Caixa runs, also for a box that is only read, their days are listed beside it, and each shows the note as it was, with what it was called then. When Caixa does not run, the page says what is needed. Caixa hands out the reader under a policy of its own.
- **Files:** caixa/obsidian/earlier.py, served.py (new), reader.py, page/earlier.js (new) and the page's other scripts, caixa/service.py, caixa/web.py, tests/test_obsidian_earlier.py (new), tests/test_worker_protocol.py, tests/fixtures/note_box.py, web/tests/e2e-obsidian-earlier.test.ts (new)
- **Errors:** None.
- **Verify:** Earlier versions 11 passed; with the reader, import, update, repository, protocol, server and the served pages of photos, audio and video: 201 passed. Browser: earlier versions 3, reader 15 passed. mypy 41 as before. With 10,000 notes and 1,500 commits: the days 0.3 seconds the first time, 0.1 after; a version 0.1.

### Review

2026-12-30: Clean. Only versions of a note that the box has can be asked for, by their day, and they are cleaned as every note is. Nothing is written.

## Notes

Append-only running log. Each entry dated.
