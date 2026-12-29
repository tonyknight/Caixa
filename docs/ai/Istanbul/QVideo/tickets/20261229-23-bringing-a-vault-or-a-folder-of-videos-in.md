---
id: 20261229-23-bringing-a-vault-or-a-folder-of-videos-in
title: Bringing a vault or a folder of videos in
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

The importer *Video*, its preview, and its undo.

## Acceptance criteria

- [x] A vault comes in whole, by its own name and purpose.
- [x] A plain folder becomes a vault, or is added to one, after two questions.
- [x] The preview says what a person needs to know, the room included.
- [x] Undo leaves the box as it was.

## Context

Requirements: D32; R17.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

The importer *Audio* does all of it already for the vaults of qaudio. It becomes the shared one (`caixa/vaults/importer.py`, `undo.py`, `names.py`), and *Video* says what is different: its two questions, its words, what a preview tells, and that stills are made at the end. A dry run of qvideo says of each video whose it is, its year and its tags, so that the preview can speak of them.

### T01: What a dry run says of a video

Files: tools/qvideo/src/qvideo/importer.py, tools/qvideo/tests/test_import.py, tools/qvideo/docs/Using qvideo from another program.md

`Outcome` has the artist, the year and the tags of a file that would come.

Verify: python -m pytest -q tests/test_import*.py (in tools/qvideo)

- [x] done

### T02: One importer and one undo for vaults

Files: caixa/vaults/{__init__,names,importer,undo}.py, caixa/collectors/audio.py, caixa/audio/{names,undo}.py, caixa/undo.py

Moved, not changed: what audio does is said by its class. Its tests stay as they are.

Verify: python -m pytest -q tests/test_audio_import.py tests/test_audio_folder.py tests/test_audio_undo.py tests/test_audio_many.py

- [x] done

### T03: The importer Video

Files: caixa/collectors/video.py (new), caixa/video/__init__.py, caixa/collectors/registry.py, pyproject.toml, caixa/service.py, tests/conftest.py, tests/test_video_import.py, tests/test_video_folder.py, tests/test_video_undo.py (new)

A vault or several come in whole; a plain folder becomes Music Videos or Home Videos, or adds to one; preview, room, move, stop and go on, undo.

Verify: python -m pytest -q tests/test_video_import.py tests/test_video_folder.py tests/test_video_undo.py

- [x] done

### T04: The importer in the window

Files: web/src/client/{options-form.ts,api.ts,locales.ts,components/Progress.tsx,pages/ImportPage.tsx,pages/JobsPage.tsx}, web/tests, caixa/data/web/app.js

Its words, its steps, and a suggested name that follows the answer before it.

Verify: cd web && npx vitest run tests/import-page.test.tsx tests/options-form.test.ts tests/progress.test.tsx tests/jobs-page.test.tsx

- [x] done

## Completion report

- **Outcome:** The importer *Video* takes a folder. A qvideo vault, or a folder with several, comes in whole by its own name and purpose, with stars, plays, playlists and answers. A plain folder becomes a vault (**Music Videos** and **Home Videos** are suggested, and the name follows the first answer until another is typed) or adds to one that the box has. The preview says how many, by whom, from which years, which tags, how much room, what will not play in a browser, what has no date, what stays and why. Stills and loudness are made in the same job. Undo leaves the box as it was; a move cannot be undone and says so first. How far a copy is, is told in bytes.
- **Files:** caixa/vaults/{__init__,names,importer,undo,kinds}.py, caixa/collectors/{audio,video,registry}.py, caixa/audio/{__init__,names,upkeep}.py, caixa/video/__init__.py, caixa/{undo,service}.py, pyproject.toml, README.md, tools/qvideo/src/qvideo/importer.py and its guide for other programs, web/src/client/{api,locales,options-form}.ts, components/Progress.tsx, pages/{ImportPage,JobsPage}.tsx, caixa/data/web, tests/test_video_{import,folder,undo}.py and others
- **Errors:** None left. The importer and the undo of audio were moved into the shared part; all of the tests of audio pass as they were (one listed the importers that ask questions, and now has two).
- **Verify:** test_video_import, _folder, _undo, test_collector_contract: 56 passed; test_audio_import, _folder, _many, _undo, _box, _upkeep, test_undo: passed; window tests: 109 passed; tools/qvideo test_importer, test_commands, test_documents: 52 passed; mypy 41 errors in Caixa as before, none in qvideo.

## Review

Clean. Looking up the artists of a new vault, and what the page and Settings show of it, belong to tickets 25 and 28.

## Notes

Append-only running log. Each entry dated.
