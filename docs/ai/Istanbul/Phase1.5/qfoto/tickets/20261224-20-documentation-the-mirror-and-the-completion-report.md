---
id: 20261224-20-documentation-the-mirror-and-the-completion-report
title: Documentation, the mirror and the completion report
type: chore
priority: medium
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-05-the-speed-trial
- 20261224-19-every-mode-end-to-end
subtasks: []
---
## Description

What a new user, an heir and the maintainer need to read; the workflow that publishes qfoto; and the
maintainer's trial with real photos.

## Acceptance criteria

- [ ] qfoto's `README.md` takes someone new from installing it to their gallery.
- [ ] A note in `.qfoto/` tells an heir what the folder is and how to read it without qfoto.
- [ ] Caixa's README and `Development.md` are up to date.
- [ ] A workflow mirrors `tools/qfoto/` as Chattr's is mirrored; how to make its token is written down, and the maintainer has added it or been told it is waiting.
- [ ] A testing guide for the maintainer's own photos, in Safari and Firefox too.
- [ ] The project verify command passes, and the completion report is written.

## Context

R16, R1.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

What a new user, an heir and the maintainer read; the workflow that publishes qfoto. Ticket 05, the
maintainer's own speed trial, is still open: everything that does not wait for it is done here.

### T01: A library explains itself

Files: `src/qfoto/gallery/README.txt`, `src/qfoto/index.py`, `tests/test_index.py`

`.qfoto/README.txt`: plain text that opens anywhere, for someone who finds the folder years from now.
What the folder is, how the photos are filed, what each thing in `.qfoto` is and which of it can be made
again, how to read the database with any SQLite program, with a few questions to ask it. Each question
is run by a test. Written once; what a person adds to it stays.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T02: qfoto's own README and documents

Files: `README.md`, `docs/(2026-12-24) qfoto Rules.md`, `docs/(2026-12-24) qfoto Schema.md`,
`docs/Using qfoto from another program.md`, `tests/test_documents.py`

From installing it to the first gallery, on a Mac, Linux and Windows; every command; the search with
examples; what qfoto never does; where the data is; the map's source; who can open a served gallery. The
Rules and the Schema stand in qfoto's own repository too, the same word for word. A test follows the
README: the commands it names exist, its searches can be read, its links lead somewhere.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

### T03: The mirror

Files: `.github/workflows/mirror-qfoto.yml`, `tools/mirror/mirror-chattr.sh`, `tools/mirror/README.md`,
`tests/test_mirror.py`

As Chattr's: a fast-forward of `git subtree split`, never forced, with a token of its own that the
maintainer makes. A dry run against the real qfoto repository.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_mirror.py`

- [ ] done

### T04: Caixa's documents, and the maintainer's trial

Files: `README.md`, `Development.md`, `docs/ai/Istanbul/Phase1.5/qfoto/`

What qfoto is and where it stands, in Caixa's README and `Development.md`; the guide to trying it with
one's own photos, on a Mac, in Safari and Firefox too.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_mirror.py`

- [ ] done

### T05: The project verify command and the completion report

Files: `docs/ai/Istanbul/Phase1.5/qfoto/`

Verify: the project verify command of the Requirements.

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
