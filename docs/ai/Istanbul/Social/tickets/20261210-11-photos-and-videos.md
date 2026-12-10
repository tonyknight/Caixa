---
id: 20261210-11-photos-and-videos
title: Photos and Videos
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Photos (albums, lightbox per album) and Videos pages
parent:
depends_on:
- 20261210-09-the-dashboards
subtasks: []
plan_status: done
---
## Description

Photos and Videos (R10, D13): the flat grid, each album's own view (from the left bar and the
album chips), the lightbox, videos that play.

## Acceptance criteria

- [x] `Photos/Photos.html` shows every picture; an album (left bar entry or chip, `#album-…`) only its own; counts shown.
- [x] `Videos/Videos.html` lists the videos, which play in the browser.
- [x] Thumbnails from `.data/social/`, each a link to its file; the lightbox with next and previous.
- [x] From disk, served, read-only: no script error; screenshots looked at (R14).

## Context

R10, D13. Chattr `lightbox.js`; the pieces approach of the index and PDF view.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: The Photos and Videos pages
Files: `caixa/social/pages.py` (`Social/<Platform>/Photos/Photos.html`: every picture newest first as a thumbnail linking to its file (each knows its album and date), a chip for All and for each album with its count, an anchor per album (`#album-<id>`) as the left bar and the dashboard link to; the first screen in the page, the rest as data pieces in `Photos/.data/`; `Social/<Platform>/Videos/Videos.html`: each video playable in the page (with its thumbnail as poster) and a link to its file, newest first), `caixa/social/templates/photos.html`, `videos.html` (new), `social.html` (styles), `tests/test_social_photos.py` (new), `tests/test_social_posts.py` (the album links are checked again: the Photos page exists).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_photos.py tests/test_social_posts.py tests/test_social_dashboard.py`
- [x] done

### T02: An album at a time, in the page and in the lightbox
Files: `caixa/social/templates/social.js` (the pieces' loading shared by Posts and Photos; on a Photos page: the chips and `#album-<id>` (from the left bar too) show one album, the others taken out of the page so the lightbox goes from picture to picture within it; All shows every one; the chips hidden until the script shows them), `web/tests/e2e-social.test.ts` (an album from its link, All, the lightbox within an album, the Videos page).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_photos.py tests/test_web_server.py && cd web && pnpm exec vitest run tests/e2e-social.test.ts`
- [x] done

## Completion report

- **Outcome:** `Social/<Platform>/Photos/Photos.html` has every picture newest first as a thumbnail linking to its file, a chip for All and for each album with its count, and an anchor per album that the left bar and dashboard link to. Pictures past the first screen are data pieces. A chip or an `#album-<id>` link shows one album, and the lightbox then moves only within it. `Social/<Platform>/Videos/Videos.html` plays each video in the page, with its thumbnail as poster, its post's caption and a link to the file. The shared script has one piece loader for Posts and Photos. Looked at in light and dark, with no script errors.
- **Files:** `caixa/social/pages.py`, `caixa/social/templates/{photos.html,videos.html}` (new), `social.html`, `social.js`; `tools/chattr/src/chattr/templates/sidebar.css` (the left bar scrolls on its own); `tests/test_social_photos.py` (new, 5 tests), `tests/test_social_posts.py` (album links checked again), `web/tests/e2e-social.test.ts` (2 more tests).
- **Errors:** `jinja2.Markup` is gone from this Jinja (now `markupsafe.Markup`). The browser test first built a file URL with `pathToFileURL`, which encoded the `#`. Its last step clicked a left-bar entry, but the test box has no left bar (no messages); it now follows an `#album-…` link the way a left-bar entry does. The screenshots showed that a long left bar could not scroll and lost its background below the window; it now scrolls (Chattr's `sidebar.css`; today's index, find and documents browser tests still pass). They also showed the export's label "Videos" as each video's caption; a video now takes its post's caption.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_photos.py tests/test_web_server.py tests/test_social_posts.py`: 34 passed; Chattr `tests/test_render_pages.py`: 52 passed; `web` `e2e-social`, `e2e-categories`, `e2e-find`, `e2e-documents`: 24 passed. mypy: 41, unchanged.

## Review

2026-12-10, in session. **Verdict: clean, one minor.** Red then green for both tasks.

- *Minor:* on the Posts page, a year chosen hides the other posts but leaves them in the page, so the lightbox's arrows still reach their pictures; Photos takes them out instead. A small follow-up if the maintainer notices it.

## Notes

Append-only running log. Each entry dated.
