---
id: 20261206-04-rename-and-import
title: Rename and import
type: feature
priority: medium
status: done
created: 2026-12-06
updated: 2026-12-06
closed: 2026-12-06
notes: ''
parent:
depends_on:
- 20261206-03-look-for-names-in-one-go
subtasks: []
plan_status: done
---
## Description

`library.handoff` renames the ticked files (with edits), imports the folder's ready files with the organized import, scans again and reports what was renamed, imported and left; the import's warning says truly what happens to tags. Requirements R23, R24, D9.

## Acceptance criteria

- [ ] Refuses without `confirm`, when nothing is ticked, and for a folder not scanned
- [ ] Edited names are applied, renamed files are imported and their originals deleted, and a rescan says what is left
- [ ] The tags wording says: tags a model made are removed, the names' tags stay
- [ ] Command and protocol list

## Context

Requirements R16-R24 and D5-D9 (amended 2026-12-06); the plan approved 2026-12-06; the tickets 20261205-01 to 09 it builds on.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: `library.handoff(folder, file_ids, names, confirm)` is one job (`library-handoff`). Before a job is made it refuses without `confirm`, for a folder never scanned, a ticked number that is not a file of the folder, a name for a file that is not ticked, a name that cannot be a file name, and when nothing is ticked and no file of the folder is ready. The job accepts each ticked proposal (or edits it to the name given), renames those files in place (`rename`, with every refusal reported and the others going on), then runs the ordinary organized import of the folder (the import branch of the job runner, so undo records, the index and the rescan that says what is left all stay as they are). The result is the import's with `renamed`, `edited`, `renames` and `refused`. The truthful tags wording (tags a model made are removed, the tags in your file names stay) replaces "the box's existing tags are cleared" in the confirmation and the documentation. Command `caixa library handoff`.

### T01: the job, the checks and the wording
Files: `caixa/service.py`, `caixa/library/rename.py` (`check_name`), `web/src/client/locales.ts`, `docs/Documentation/Collector.md`, `tests/test_library_handoff.py` (new)
Verify: `python -m pytest tests/test_library_handoff.py -q`
- [ ] todo
- [x] done
### T02: command and protocol
Files: `caixa/cli.py`, `tests/test_worker_protocol.py`, `tests/test_library_import.py`, `tests/test_library_handoff.py`
Verify: `python -m pytest tests/test_library_handoff.py tests/test_worker_protocol.py tests/test_library_import.py -q`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `library.handoff` is one job: the ticked proposals are accepted (or edited to the names typed), those files are renamed in place, and the folder's ready files go through the ordinary organized import, which deletes each original once filed and scans the folder again (`library` in the result says what is left). It refuses before a job without `confirm`, for an unscanned folder, an id that is not a file of the folder, a name for an unticked file, a bad name, and when nothing is ticked and nothing is ready; a ticked file that changed is refused while the rest go on. The confirmation and the documentation now say truly what happens to tags: those a model made are removed, the tags in your file names stay. Command `caixa library handoff`.
- **Files:** `caixa/service.py`, `caixa/library/rename.py`, `caixa/cli.py`, `web/src/client/locales.ts`, `docs/Documentation/Collector.md`, `tests/test_library_handoff.py` (new), `tests/test_worker_protocol.py`
- **Errors:** the earlier confirmation said the box's existing tags are cleared, which was false (`_clear_tags` removes tags a model made and unused ones); corrected in English, Chinese and the documentation
- **Verify:** `python -m pytest tests/test_library_handoff.py tests/test_library_import.py tests/test_worker_protocol.py -q`; full Python suite (2621) and web suite (367) green at close

## Notes

Append-only running log. Each entry dated.
