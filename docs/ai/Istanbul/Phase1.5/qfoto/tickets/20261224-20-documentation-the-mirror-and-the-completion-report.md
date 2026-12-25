---
id: 20261224-20-documentation-the-mirror-and-the-completion-report
title: Documentation, the mirror and the completion report
type: chore
priority: medium
status: done
created: 2026-12-24
updated: 2026-12-25
closed: 2026-12-25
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

- [x] qfoto's `README.md` takes someone new from installing it to their gallery.
- [x] A note in `.qfoto/` tells an heir what the folder is and how to read it without qfoto.
- [x] Caixa's README and `Development.md` are up to date.
- [x] A workflow mirrors `tools/qfoto/` as Chattr's is mirrored; how to make its token is written down, and the maintainer has added it or been told it is waiting.
- [x] A testing guide for the maintainer's own photos, in Safari and Firefox too.
- [x] The project verify command passes, and the completion report is written. (qfoto's own parts all pass; Caixa's suite ends with four older failures about PDFs, named below.)

## Context

R16, R1.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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

- [x] done

### T04: Caixa's documents, and the maintainer's trial

Files: `README.md`, `Development.md`, `docs/ai/Istanbul/Phase1.5/qfoto/`

What qfoto is and where it stands, in Caixa's README and `Development.md`; the guide to trying it with
one's own photos, on a Mac, in Safari and Firefox too.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_mirror.py`

- [x] done

### T05: The project verify command and the completion report

Files: `docs/ai/Istanbul/Phase1.5/qfoto/`

Verify: the project verify command of the Requirements.

- [x] done

## Completion report

- **Outcome:** Someone new gets from qfoto's README to a gallery, with the two pictures, every command, the search by example, what qfoto never does and who can open a served gallery; its commands, searches and links are followed by a test. Whoever finds a library finds `.qfoto/README.txt`, in plain text, with questions for the database that a test asks too. qfoto's repository gets the Rules and the Schema word for word. `mirror-qfoto.yml` publishes `tools/qfoto/` as Chattr's is published; it runs by itself on pushes to `main` and `working`, with the token the maintainer made. Caixa's README and `Development.md` tell where qfoto stands. The maintainer's testing guide is in the Completion document. After an import, scan or rebuild, qfoto says where the gallery is.
- **Files:** `tools/qfoto/README.md`, `tools/qfoto/docs/`, `src/qfoto/data/README.txt`, `src/qfoto/index.py`, `src/qfoto/cli.py`, `src/qfoto/gallery/chart.js`, `gallery/map.js`; `tests/test_documents.py`, `tests/needed.py`; `.github/workflows/mirror-qfoto.yml`, `tools/mirror/`, `tests/test_mirror.py`; `README.md`, `Development.md`; the Completion document.
- **Errors:** The project's verify command found what the tickets' own runs had not. The map threw an error when its window changed size within a moment of it moving (tested now). A helper of qfoto's tests was imported from `conftest`, which beside Chattr's tests is another file; three tests failed without the optional rawpy, where they should have skipped or counted for themselves; one click in a browser test could come in the very frame the panel was drawn anew. On a slowed computer the map coming closer took 167 ms in one run against a target of 150: it is now drawn no larger than the screen while it comes closer, and its names go straight onto it, which brings the slow frames down by about 15%. The made-up camera RAW said its colours the wrong way round, and a test had looked away; the photo is right now, and the test looks at the colours of a developed RAW.
- **Verify:** on 2026-12-25, on `working` with the Caixa integration in it: qfoto 637 passed, `mypy` no issues in 45 files; `node --test` (gallery and browser) 124 passed; Caixa's whole suite, qfoto's and Chattr's with it, 3,487 passed, 75 skipped, 4 failed. The four are about scans and PDFs (`test_library_analyze` one, `test_perf_pdf_ai` two, `test_pdf_family` one) and failed in the same way before qfoto, so the command as a whole does not end green in this container. `pytest -m slow tests/test_speed.py`: 1 passed; every target met at 200,000 photos (first photos 305 ms, and 1,109 slowed six times; longest pause while scrolling 17 and 50; the next photo 9 and 46).

## Review

2026-12-25, in session. **Verdict: minors only.** The maintainer closed the speed trial (05), the mirror runs by itself, and
the report is written. After the push of 2026-12-25 qfoto's repository held the same files as `tools/qfoto/`.

Minor: Caixa's suite ends with four older failures about scans and PDFs, which are not qfoto's. The map's figure on a slowed
computer varies from run to run (67 to 150 ms), as the container has no graphics chip. Firefox, Windows and a move with real
photos are untried, as far as this ticket knows.

## Notes

Append-only running log. Each entry dated.

### 2026-12-24
Mirrored by hand to qfoto's own repository for the maintainer's trial there, with tools/mirror/mirror-chattr.sh: 59 commits, a fast-forward of its first commit. Tried first alone, outside Caixa: installed, the trial library made, its tests passed. A rehearsed merge into main leaves the mirrored history the same, so the workflow goes on from there. The token is still to be made.

### 2026-12-24
The maintainer made the token. The mirror's workflow runs on pushes to this project's branch too, so qfoto's repository follows it while it is tried; the branch comes out of the workflow when the project is merged.

### 2026-12-25
Merged into working with the Caixa integration. The mirror follows working now, not the project's branch; its first run brought qfoto's repository level with tools/qfoto. The project verify command was run on working.
