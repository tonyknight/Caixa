---
id: 20261210-11-photos-and-videos
title: Photos and Videos
type: feature
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on:
- 20261210-09-the-dashboards
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

Photos and Videos (R10, D13): the flat grid, each album's own view (from the left bar and the
album chips), the lightbox, videos that play.

## Acceptance criteria

- [ ] `Photos/Photos.html` shows every picture; an album (left bar entry or chip, `#album-…`) only its own; counts shown.
- [ ] `Videos/Videos.html` lists the videos, which play in the browser.
- [ ] Thumbnails from `.data/social/`, each a link to its file; the lightbox with next and previous.
- [ ] From disk, served, read-only: no script error; screenshots looked at (R14).

## Context

R10, D13. Chattr `lightbox.js`; the pieces approach of the index and PDF view.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

### T01: The Photos and Videos pages
Files: `caixa/social/pages.py` (`Social/<Platform>/Photos/Photos.html`: every picture newest first as a thumbnail linking to its file (each knows its album and date), a chip for All and for each album with its count, an anchor per album (`#album-<id>`) as the left bar and the dashboard link to; the first screen in the page, the rest as data pieces in `Photos/.data/`; `Social/<Platform>/Videos/Videos.html`: each video playable in the page (with its thumbnail as poster) and a link to its file, newest first), `caixa/social/templates/photos.html`, `videos.html` (new), `social.html` (styles), `tests/test_social_photos.py` (new), `tests/test_social_posts.py` (the album links are checked again: the Photos page exists).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_photos.py tests/test_social_posts.py tests/test_social_dashboard.py`
- [x] done

### T02: An album at a time, in the page and in the lightbox
Files: `caixa/social/templates/social.js` (the pieces' loading shared by Posts and Photos; on a Photos page: the chips and `#album-<id>` (from the left bar too) show one album, the others taken out of the page so the lightbox goes from picture to picture within it; All shows every one; the chips hidden until the script shows them), `web/tests/e2e-social.test.ts` (an album from its link, All, the lightbox within an album, the Videos page).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_photos.py tests/test_web_server.py && cd web && pnpm exec vitest run tests/e2e-social.test.ts`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
