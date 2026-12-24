---
id: 20261224-17-serving-and-making-albums
title: Serving, and making albums
type: feature
priority: medium
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-14-the-metadata-panel-and-the-detail-view
- 20261224-15-smart-albums-and-albums
subtasks: []
---
## Description

`qfoto serve`: the same gallery, on this computer only, with what a folder cannot do: making and
changing smart albums and albums.

## Acceptance criteria

- [ ] It listens on this computer's own address only, and refuses requests made for another name or by another site.
- [ ] Nothing outside the Master Folder is served, by any path; the database and logs are not served.
- [ ] No script runs but qfoto's own.
- [ ] The current query is saved as a smart album, renamed, changed, moved and removed; an album is made and photos put in and taken out.
- [ ] From the folder and with `--read-only`, none of that is offered, and all albums work.
- [ ] Videos can be moved through.

## Context

R13, R10, D22.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

`qfoto serve <Master Folder> [--port N] [--read-only] [--open]` serves the library's own `index.html`
and files. The page learns from a mark the server puts in it that albums can be changed; without that
mark (from the folder, `--read-only`, any other web server) nothing of it is offered. A change is one
call, answered with the albums as they are then, so the page never guesses. The library is only open,
and locked, during a change, so an import or a scan can run while the gallery is served.

### T01: The server: this computer only, and nothing but photos and the gallery

Files: `src/qfoto/serve.py`, `src/qfoto/cli.py`, `src/qfoto/index.py`, `tests/test_serve.py`

Listens on 127.0.0.1. Refuses a request whose `Host` is another name (a site that points its own name
here), and one another site's page makes, except following a link to the gallery itself. Serves photos
and videos of the Master Folder, by the kinds of file a library may have, and of `.qfoto` only
`gallery/`, `thumbs/` and `faces/`; the path is checked as it is asked for and again as the disk has it,
so that neither `..`, a link, nor another spelling leads elsewhere. Scripts run from `.qfoto/gallery/`
only (Content-Security-Policy). Parts of a file (`Range`), so that videos can be moved through;
unchanged files are not sent again. When a library's gallery is of another version, all of it is made
anew, also the full metadata.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: Changing albums through the server

Files: `src/qfoto/serve.py`, `src/qfoto/album_changes.py`, `tests/test_serve.py`, `tests/test_albums.py`

One address for all changes: make, change (name, about, query, folder and place, all in one step, or
none of it), remove, put photos in, take them out. Only from the gallery's own page; not at all with
`--read-only`. What cannot be done is answered in a sentence. One change at a time.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T03: Selecting several photos

Files: `src/qfoto/gallery/grid.js`, `gallery.js`, `gallery.css`, `tests/browser/serve.test.mjs`, `tests/browser/open.mjs`

Where albums can be changed: ⌘-click or Ctrl-click adds a photo or takes it away, Shift-click and
Shift with the arrows take all up to there, ⌘A all of them, X the chosen one, Escape none. A bar says
how many there are and what can be done with them.

Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`

- [ ] done

### T04: Making and changing smart albums and albums in the gallery

Files: `src/qfoto/gallery/changes.js`, `albums.js`, `box.js`, `info.js`, `gallery.js`, `gallery.css`, `src/qfoto/index.py`, `tests/browser/serve.test.mjs`

**Save** in the search box keeps the query as a smart album. In the left panel, **+** makes an album or
a folder, and **…** beside an entry changes its name, words, query, folder and place, or removes it.
**Add to album** for the selected photos, or the one on the right; **Take out** while an album is shown.
What is shown follows: an album renamed while it is looked at is still looked at. All of it by keyboard.

Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
