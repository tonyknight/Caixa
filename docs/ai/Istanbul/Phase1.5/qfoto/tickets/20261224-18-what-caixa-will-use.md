---
id: 20261224-18-what-caixa-will-use
title: What Caixa will use
type: feature
priority: medium
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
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

- [ ] `index.html#photo=<fingerprint>` opens the photo from the folder and served, after an edit, a move, a rename and a rebuild; the first 16 characters are enough.
- [ ] `people.yaml` joins names into one person in the panel and in `person:`, shows the name to show, and links to their page; the way back is shown when it is given.
- [ ] Without `people.yaml` everything works as before.
- [ ] Import, scan, rebuild and the list of a person's photos and faces are Python calls with progress, cancelling, a workers setting and a result.
- [ ] A small program in the tests uses only these, as Caixa will.
- [ ] Each promise is written down in qfoto's own docs, with how a change to it would be versioned.

## Context

R14, D24 to D27.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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

- [ ] done

### T02: One person under many names, their page, and the way back

Files: `src/qfoto/gallery/people.js`, `tree.js`, `search.js`, `suggest.js`, `panel.js`, `info.js`,
`gallery.js`, `gallery.css`, `tests/gallery/people.test.mjs`, `tests/browser/people.test.mjs`

The panel, `person:`, the words and the suggestions know a person by every name. Their page is a small
link beside them; the way back stands before the title. A link that the page cannot reach is left out,
such as one that leads out of the folder when `qfoto serve` serves only the folder.

Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`

- [ ] done

### T03: The lasting link, after an edit, a move, a rename and a lost database

Files: `src/qfoto/originals.py`, `src/qfoto/scan.py`, `src/qfoto/rebuild.py`, `tests/test_rebuild.py`,
`tests/browser/link.test.mjs`

The original fingerprint of a photo that another program edited is only in the database. So that the link
also survives a lost database, those few are written to `.qfoto/data/originals.json` too, and a rebuild
reads them.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [ ] done

### T04: The Python calls, and all of it written down

Files: `src/qfoto/commands.py`, `tests/test_commands.py`, `tests/another_program.py`,
`docs/Using qfoto from another program.md`

Import, scan, rebuild, serve, the people with their faces, a person's photos, and writing the people file,
each with a folder as its first value and a result; the long ones with progress, cancelling and workers.
A small program in the tests uses only these.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
