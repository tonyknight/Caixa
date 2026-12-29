---
id: 20261229-27-a-person-s-videos
title: A person's videos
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

Their videos on an identity's page and in their calendar.

## Acceptance criteria

- [x] Videos stand beside the photos on an identity's page, and lead to the page that plays them.
- [x] The calendar has one entry for each day.

## Context

Requirements: D35.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

As with photos: qvideo says when each person is in the videos of a vault, Caixa hands that to the pages as a group of links with pictures, and nothing is copied. A day is one entry, which leads to that person's videos of the day on the page that plays them. A box with several vaults of home videos has a row of pictures for each, as each has a page of its own.

### T01: When someone is in the videos

Files: tools/qvideo/src/qvideo/commands.py, the guide "Using qvideo from another program", tests/test_commands.py

`appearances(root, latest=12)`: for each person the days, with how many videos and a link to them, and the latest ones

Verify: `python -m pytest tests/test_commands.py tests/test_documents.py`

- [x] done

### T02: On their page, on their tile and in their calendar

Files: caixa/video/people.py, caixa/documents/people.py, caixa/dashboard.py, caixa/service.py, tools/chattr/src/chattr/{pages.py,templates/page.html,templates/base.html,templates/index.html}, tests/test_video_person.py

`on_pages`; several groups of one source; the pages are drawn after an import of videos

Verify: `python -m pytest tests/test_video_person.py tests/test_photos_pages.py`

- [x] done

### T03: In the browser

Files: web/tests/e2e-video.test.ts

From an identity's page to a day and to a video, from the folder and served, and back

Verify: `npx vitest run tests/e2e-video.test.ts`

- [x] done

## Completion report

- **Outcome:** The home videos that someone is in stand on their page beside their photos: a row of the latest, with a link to all of them, and one entry for each day, which leads to their videos of that day on the page that plays them. Their calendar, their tile and the counts have them too. Someone who is only in videos has a page, the owner of the box included. With several vaults each has a row of its own, as each has a page of its own. Nothing is copied. Artists are on none of these pages.
- **Files:** tools/qvideo: appearances(), its guide and tests; caixa/video/people.py (on_pages), caixa/documents/people.py, caixa/dashboard.py, caixa/service.py, caixa/cli.py; tools/chattr/src/chattr/pages.py and templates/{page,base}.html; tests/test_video_person.py, tests/test_video_people.py, web/tests/e2e-video.test.ts
- **Errors:** The command `caixa identities match, new, tag, undo` ended before the pages of people in photos and videos were drawn, so they were left as they were until the next change. It waits for them now. Found by an import in the next test that failed.
- **Verify:** tests/test_video_person.py 6 and tests/test_video_people.py 14 passed; photos (pages, names, only), identities, command line, dashboard, reset, box and pages of videos passed. In the browser: e2e-video 15 passed, the page of a person among them from the folder, served and read-only, light and dark, wide and narrow. Chattr (index, render, pages, find) 153 passed; qvideo (commands, documents) 29 passed, mypy clean; type check of Caixa 41 as before. 5,040 days of one person are drawn within the 15 seconds that the test allows.

## Review

Clean. Both acceptance criteria are met and tested.

## Notes

Append-only running log. Each entry dated.
