---
id: 20261230-06-import-from-a-folder
title: Import from a folder
type: feature
priority: high
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-04-the-bare-reader-and-the-speed-trial
- 20261230-05-notes-in-the-master-database
subtasks: []
plan_status: done
---
## Description

**Import from a folder:** what comes in, the preview, copying, importing again, the command line (R6; D5 to D12, D36).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] The made-up vault comes in: every note byte for byte in its folder, with the date of its file, and nothing else of the vault.
- [x] Imported again, each line of the Rules' section 11 holds. What is the same is not written and not logged.
- [x] What someone changed or put into the box by hand is kept beside, and named.
- [x] Stopped or killed after any step, the same import run again ends as one that was not.
- [x] The preview and the questions say what D7, D8 and D36 say (identities come with ticket 15), and write nothing.
- [x] `caixa import obsidian <folder>` and `caixa again` do it. The large vault comes in within 60 seconds.

## Implementation plan

Status: done
Current task: 

The vault is read and drawn first, then compared with the box, then the files are put in place, then the database is written in one step, then the reader. What is about to be written is noted before, so that an import that was killed does not take its own files for somebody's.

### T01: Files into the box

Files: caixa/obsidian/files.py; tests/test_obsidian_files.py

Copies through a folder of their own, each checked; what somebody changed is kept beside; what is moved leaves no empty folder.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_files.py

- [x] done

### T02: Bringing a vault in, and up to date

Files: caixa/obsidian/importing.py, store.py, vault.py; tests/test_obsidian_import.py

What is new, changed, moved, gone; dates; the reader drawn; stopped at every step.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_import.py

- [x] done

### T03: The importer

Files: caixa/collectors/obsidian.py, pyproject.toml; tests/test_obsidian_import.py, tests/test_collector_contract.py

Questions, preview, run; the command line; the time that the large vault takes.

Verify: PYTHONUNBUFFERED=1 python -m pytest -q tests/test_obsidian_import.py tests/test_collector_contract.py; python -m pytest -q -m slow tests/test_obsidian_speed.py; python -m mypy --python-version 3.12 caixa

- [x] done

## Completion report

- **Outcome:** A vault that is a folder comes into the box by `caixa import obsidian <folder>`, with a preview, and importing it again brings the box up to date: new, changed, moved, gone and there again. What somebody changed in the box by hand is kept beside.
- **Files:** caixa/collectors/obsidian.py, registry.py, pyproject.toml, caixa/obsidian/importing.py, files.py, store.py, vault.py, taking.py, dates.py, reader.py, tests/test_obsidian_import.py, test_obsidian_files.py, test_obsidian_speed.py, test_obsidian_vault.py, test_collector_contract.py; one line in the Rules
- **Errors:** Putting files in place one at a time took 3.5 of 6 seconds for waiting alone; they now go by the hundred. Notes that a Mac keeps only in iCloud would have been marked as gone; they are now named as not readable this time, and stay (a line in the Rules says so).
- **Verify:** The import, files and importer tests 69 passed, among them an import killed at each of more than 20 steps and run again; mypy 41 as before; tried from the command line. The large vault, 10,000 notes: 8.7 seconds the first time, 5.1 again, 2.5 for the preview.

### Review

2026-12-30: Clean. Everything but the reading of notes works without the four packages, so a Caixa that was pulled and not installed again says what to install. Which identities are linked to is said in the preview with ticket 15; the vault as a repository comes with ticket 8. Renaming only the capitals of a folder on a disk that does not tell them apart is written for, and could not be tried here: this computer has no such disk.

## Notes

Append-only running log. Each entry dated.
