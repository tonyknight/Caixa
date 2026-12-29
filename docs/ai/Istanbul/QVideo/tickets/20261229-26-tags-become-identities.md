---
id: 20261229-26-tags-become-identities
title: Tags become identities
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

The people in home videos lead to the box's identities.

## Acceptance criteria

- [x] A tag that is the name, or another name, of an identity is matched by itself.
- [x] Every other is listed once: this person, a new person, or a subject.
- [x] A merge, a rename, or an identity deleted or set aside holds at the next import.
- [x] No artist becomes an identity or is matched to one.

## Context

Requirements: D33, D34; R18.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

Every tag of the home videos is a found name of the box (source `video_tag`), as the names in photos are (`photo_person`), and what is decided about it holds by itself: a merge, a rename and a removal are in the box's database already, and a subject is kept in the vault, which is where the owner's answers are. The database needs no migration after all: since its version 8 a found name may be a `video_tag`, and `tag`, kept without an identity, is what a subject is. What photos and videos do alike (whose a name is, who was removed, what is no longer there, the list for the tool) is shared.

### T01: What Caixa needs of qvideo

Files: tools/qvideo/src/qvideo/{commands,tags}.py, the guide "Using qvideo from another program", tests/test_tags.py, tests/test_commands.py

`say(…, unanswered=…)` takes an answer back; `read_people`; `tag_key`, how names are compared

Verify: `python -m pytest tests/test_tags.py tests/test_commands.py tests/test_documents.py`

- [x] done

### T02: Whose a tag is

Files: caixa/identities/media.py, caixa/photos/people.py, caixa/video/people.py, caixa/identities/names.py, tests/test_video_people.py

A name or another name of an identity is matched by itself, the owner's too; a person that a file names becomes an identity; the others wait; the people file; no artist

Verify: `python -m pytest tests/test_video_people.py tests/test_photos_people.py tests/test_photos_names.py`

- [x] done

### T03: When it is followed

Files: caixa/service.py, caixa/video/__init__.py, caixa/collectors/video.py, caixa/cli.py

After an import, an undo, a reset, a change to people, and an answer on the page of the videos; the import says how many names wait

Verify: `python -m pytest tests/test_video_people.py tests/test_video_import.py tests/test_video_undo.py`

- [x] done

### T04: Names to match

Files: tools/chattr/src/chattr/templates/index.{js,html}, web/tests/e2e-video.test.ts

How many videos, a still, and three answers: this person, a new person, a subject; and taken back

Verify: `npx vitest run tests/e2e-video.test.ts tests/e2e-names.test.ts`

- [x] done

## Completion report

- **Outcome:** Whoever is in the home videos is known in the box. A tag that is the name, or another name, of an identity is matched by itself, the box owner included; someone whom a file names in a field for people becomes an identity by itself; every other tag stands once in Names to match, with how many videos have it, a still and a link to them, and is answered there: this person, a new person, or a subject. Each answer can be taken back. What is answered on the page of the videos is known in the box as well, and what is answered in one vault holds in the others. A merge, a new name, and an identity deleted or set aside hold at the next import, after a reset and after an undo. No artist becomes an identity or is matched to one. An import says how many names wait.
- **Files:** caixa/video/people.py, caixa/identities/{media,names}.py, caixa/photos/people.py (what photos and videos do alike is shared), caixa/service.py, caixa/cli.py, caixa/video/__init__.py; Names to match in tools/chattr/src/chattr/templates/index.{js,html}; tools/qvideo: say(unanswered=), read_people, tag_key, and its guide; tests/test_video_people.py, tests/fixtures/home_videos.py, web/tests/e2e-video.test.ts
- **Errors:** Found and put right on the way: a box with videos and no audio did not follow its vaults after a reset; two follow-ups at the same moment could leave the older name of a person in a vault. The Requirements foresaw a migration of the database of the box: none is needed, as found names have known a source for tags of videos since version 8, and a subject is a name kept without an identity.
- **Verify:** tests/test_video_people.py: 14 passed. Photos (people, names), reset, dashboard, audio (only, undo), video (box, import, undo, artists, pages): 73 passed. Identities, command line, worker protocol: passed. In the browser: e2e-video 11 and e2e-names 6 passed. Chattr (index, render, find): 139 passed. qvideo (tags, commands, documents, changes) passed, mypy clean. Type check of Caixa: 41 as before. With 50,000 home videos and 487 tags: 0.24 s to take, 0.32 s to write, 0.3 s to show.

## Review

Clean. All acceptance criteria are met and tested; the tests of the photos are unchanged but for one name of a function.

## Notes

Append-only running log. Each entry dated.
