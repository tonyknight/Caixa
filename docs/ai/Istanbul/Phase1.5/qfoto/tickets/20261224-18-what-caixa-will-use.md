---
id: 20261224-18-what-caixa-will-use
title: What Caixa will use
type: feature
priority: medium
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
notes: ''
parent:
depends_on:
- 20261224-10-thumbnails-video-stills-and-face-pictures
- 20261224-15-smart-albums-and-albums
- 20261224-17-serving-and-making-albums
subtasks: []
---
## Description

The promises the second project builds on: a photo's lasting link, the face pictures, the people file
with its way back, and every command as a Python call.

## Acceptance criteria

- [x] `index.html#photo=<fingerprint>` opens the photo from the folder and served, after an edit, a move, a rename and a rebuild; the first 16 characters are enough.
- [x] `people.yaml` joins names into one person in the panel and in `person:`, shows the name to show, and links to their page; the way back is shown when it is given.
- [x] Without `people.yaml` everything works as before.
- [x] Import, scan, rebuild and the list of a person's photos and faces are Python calls with progress, cancelling, a workers setting and a result.
- [x] A small program in the tests uses only these, as Caixa will.
- [x] Each promise is written down in qfoto's own docs, with how a change to it would be versioned.

## Context

R14, D24 to D27.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

What Caixa builds on: a link that never breaks, a file that says who is who, the pictures of faces, and
Python calls. Each has a test that uses it from outside, and stands in qfoto's own docs with the version
that would announce a change.

### T01: The people file

Files: `src/qfoto/people.py`, `src/qfoto/index.py`, `src/qfoto/rebuild.py`, `tests/test_people.py`

`.qfoto/people.yaml` (D26), which the command reads and never writes:

```yaml
people_version: 1
back:                       # where the gallery's way back leads
  name: Caixa
  link: ../index.html       # from the Master Folder, or a web address
people:
  - name: Ana Silva         # the name to show
    names: [Ana, A. Silva]  # what else the photos call them
    link: ../people/ana.html
```

A name belongs to one person. A file that breaks this, or that cannot be read, is refused before an
import, a scan or a rebuild begins, and the message says where. Links are `http(s)` or relative; anything
else is refused. The index keeps names as the photos have them; the page gets a small `people.js`.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: One person under many names, their page, and the way back

Files: `src/qfoto/gallery/people.js`, `tree.js`, `search.js`, `suggest.js`, `panel.js`, `info.js`,
`gallery.js`, `gallery.css`, `tests/gallery/people.test.mjs`, `tests/browser/people.test.mjs`

The panel, `person:`, the words and the suggestions know a person by every name. Their page is a small
link beside them; the way back stands before the title. A link that the page cannot reach is left out,
such as one that leads out of the folder when `qfoto serve` serves only the folder.

Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`

- [x] done

### T03: The lasting link, after an edit, a move, a rename and a lost database

Files: `src/qfoto/originals.py`, `src/qfoto/scan.py`, `src/qfoto/rebuild.py`, `tests/test_rebuild.py`,
`tests/browser/link.test.mjs`

The original fingerprint of a photo that another program edited is only in the database. So that the link
also survives a lost database, those few are written to `.qfoto/data/originals.json` too, and a rebuild
reads them.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T04: The Python calls, and all of it written down

Files: `src/qfoto/commands.py`, `tests/test_commands.py`, `tests/another_program.py`,
`docs/Using qfoto from another program.md`

Import, scan, rebuild, serve, the people with their faces, a person's photos, and writing the people file,
each with a folder as its first value and a result; the long ones with progress, cancelling and workers.
A small program in the tests uses only these.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

## Completion report

- **Outcome:** Another program can build on qfoto without knowing its insides. `index.html#photo=<16 characters>` opens the photo after an edit, a move, a rename and a lost database, from the folder and served. `.qfoto/people.yaml` makes several names one person everywhere in the gallery, links to their page, and gives the way back. `qfoto.commands` has every command as a Python call, and also who is in the photos, with their faces and photos. A small program in the tests uses only these, and a browser walks from its pages to the gallery and back.
- **Files:** `src/qfoto/people.py`, `originals.py`, `commands.py`, `index.py`, `scan.py`, `rebuild.py`, `config.py`, `library.py`, `serve.py`; `gallery/people.js` and the scripts that show names; `docs/Using qfoto from another program.md`; `tests/test_people.py`, `test_commands.py`, `another_program.py`, `test_rebuild.py`; `tests/gallery/people.test.mjs`; `tests/browser/{people,link,box}.test.mjs`.
- **Errors:** The original fingerprint of a photo edited by another program was only in the database, so its link would not have survived a lost one. Those few are now also in `.qfoto/data/originals.json` (Rules, section 6). A new library with a setting that does not exist left an empty `.qfoto` behind; settings are now checked first.
- **Verify:** `python -m pytest -q tests` 520 passed; `python -m mypy` no issues in 39 files; `node --test` gallery and browser 104 passed. With 200,000 photos: everyone in the photos in 0.6 s, writing the people file in 0.14 s.

## Review

2026-12-24, in session.

- Spec: every acceptance criterion has a test, most of them from outside, through a browser or the small program.
- Quality: a link in the people file can only be a web address or lead from the Master Folder; `javascript:` and the like are refused when the file is read. A wrong people file is refused before the work begins, never after.
- Minor: an edit made after the last scan, followed by the loss of the database before the next, cannot be told from a new photo unless it stayed at its place.
- Minor: `qfoto serve` leaves out the way back and links to pages beside the Master Folder, as it does not serve them. Caixa's own server can serve the whole box, and there they work.
- Minor: the name of the page of documentation is the maintainer's to confirm.

**Verdict: clean, three minors.**

## Notes

Append-only running log. Each entry dated.
