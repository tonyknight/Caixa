---
id: 20261228-03-the-contacts-file-outside-the-box-is-needed-for
title: The contacts file outside the box is needed for every drawing of the pages
type: bug
priority: high
status: done
created: 2026-12-28
updated: 2026-12-28
closed: 2026-12-28
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Fixes backlog bug Phase1-QaudioIntegration-b2.

Reported by the maintainer on 2026-12-28, and the cause of Phase1-QaudioIntegration-b1 on their computer: the contacts file (.vcf) chosen in Settings had been moved, and Update the pages failed with 'No such file or directory'. Caixa keeps only the file's path and reads the file anew for every import and every drawing (_name_people in caixa/collectors/chattr.py, through commands.people of Chattr). Without the file: no page is drawn, no import of messages runs, and Settings saves nothing at all, whatever was changed (save in caixa/settings.py checks the path each time). The names that the file gave before are in the box's database and are not lost. Expected: a contacts file is read once, when it is chosen, and what it says is kept in the box. Suggested fix: a small database in .caixa with the names, numbers and addresses, which an undo and a reset leave, as they do the settings; a box made before reads its file when it is opened, if the file is there.

## Acceptance criteria

- [x] A contacts file is read when it is chosen; with the file deleted, imports still name people from it, changes to people are drawn, and Settings saves
- [x] In a box whose file was gone before anything was kept, changes are drawn, imports run, everyone keeps their name, and Settings and the import say what to do
- [x] A box made before keeps what its file says when it is opened, if the file is there
- [x] Only names, phone numbers and email addresses are kept; an undo and a reset leave them, and emptying the setting takes them out

## Context

20261228-02. `caixa/settings.py` (`save`), `caixa/collectors/chattr.py` (`_options`, `_name_people`, `refresh`), `caixa/service.py` (`contacts.check`, `_attach`), Chattr's `people.py` (`Contacts.from_vcf`), `caixa/reset.py`, `caixa/undo.py`.

This Mac's Contacts are still read by each import, as they change by themselves; not being able to read them never stopped anything, and the names they gave are in the box's database.

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: A contacts file is read once, and what it says is kept in the box

- [x] T01
- **Files:** `caixa/contacts.py` (new), `caixa/settings.py`, `caixa/collectors/chattr.py`, `caixa/service.py`, `tools/chattr/src/chattr/people.py`, `web/src/client/locales.ts`, `tests/test_contacts_setting.py`, `web/tests/settings-page.test.tsx`, `docs/Documentation/Collector.md`
- **Verify:** `python -m pytest -q tests/test_contacts_setting.py tests/test_reset.py tests/test_undo.py tests/test_chattr_collectors.py`; in `web`, `pnpm exec vitest run tests/settings-page.test.tsx`
- [x] done

## Completion report

- **Outcome:** The contacts file chosen in Settings is read once, when it is chosen, and the names, phone numbers and email addresses are kept in the box (`.caixa/contacts.sqlite`). Imports, drawings and Settings use those: the file can be moved or deleted. While it is still where it was, an import reads a newer version of it. A box made before keeps what its file says when it is opened; if the file is gone by then, everything goes on with the names the box has, and Settings and the next import say to choose the file again. An undo and a reset leave what is kept; emptying the setting takes it out.
- **Files:** `caixa/contacts.py` (new), `caixa/settings.py`, `caixa/collectors/chattr.py`, `caixa/service.py`, Chattr's `people.py` (`Contacts.cards`), the texts of Settings in English and Chinese, their tests, Collector.md.
- **Errors:** None. Found by the whole suite and not of this ticket: qfoto's and qaudio's files.py differ since d36abc4 (in the backlog).
- **Verify:** The report replayed with a made-up family: a contacts file chosen, an import, the file deleted, a rename, an update. Before: the very message reported, and Settings refused to save; now it is drawn and saved. `tests/test_contacts_setting.py` 14 passed, the Settings page and browser tests 45, mypy as before (41). Whole suite: 4,260 passed, 8 failed: four older scan and PDF tests that fail in this container without the change, three tests of the serve commands that ran out of time under load and pass alone, and the one now in the backlog.

## Review

2026-12-28: clean.

## Notes

Append-only running log. Each entry dated.
