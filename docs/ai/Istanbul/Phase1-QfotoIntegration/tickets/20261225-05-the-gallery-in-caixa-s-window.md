---
id: 20261225-05-the-gallery-in-caixa-s-window
title: The gallery in Caixa's window
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-02-the-photos-importer
subtasks: []
---
## Description

Caixa's server serves the gallery at the box's own address, with a policy of its own, and passes changes of albums to qfoto.

## Acceptance criteria

- [x] The gallery opens and works at Caixa's address: photos, map, search, detail view; nothing is refused by the policy.
- [x] Scripts are let in from `Photos/.qfoto/gallery/` only, and only for the gallery's page; the policy of every other page is unchanged.
- [x] Albums and smart albums can be made and changed, through a call qfoto promises, with Caixa's own checks of who asks.
- [x] Read-only: the gallery shows everything and changes nothing.

## Context

Requirements: D18, D19, R10, R11.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: qfoto's page and its changes, for a program that serves the library itself

Files: `tools/qfoto/src/qfoto/serve.py`, `tools/qfoto/src/qfoto/commands.py`, `tools/qfoto/docs/Using qfoto from another program.md`, `tools/qfoto/tests/test_commands.py`

`gallery_page(root, address, changes=None)` gives the page and the policy it needs; `change_albums(root, asked)` does what
the gallery asks and gives the answer to send. `qfoto serve` uses both.

Verify: `cd tools/qfoto && python -m pytest -q tests/test_commands.py tests/test_serve.py tests/test_documents.py && python -m mypy`

- [x] done

### T02: The gallery at Caixa's address

Files: `caixa/web.py`, `caixa/service.py`, `caixa/photos/__init__.py`, `tests/test_photos_served.py`, `web/tests/e2e-photos.test.ts`

The gallery's page gets a policy of its own; what is private of `.qfoto` is refused; changes of albums are checked like
every other change and passed on; read-only shows everything and changes nothing.

Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_photos_served.py tests/test_web_server.py && pnpm --dir web exec vitest run tests/e2e-photos.test.ts`

- [x] done

## Completion report

- **Outcome:** The gallery opens at Caixa's own address, `/box/Photos/index.html`, and works there: photos, a person, a search, a photo at full size and the map. Its page has a policy of its own. Albums and smart albums are made and changed there; read-only, everything is shown and nothing can be changed.
- **Files:** in qfoto `serve.py`, `commands.py` (`gallery_page`, `change_albums`) and the guide; in Caixa `web.py`, `service.py` (`photos.change`), `photos/__init__.py`; `tests/test_photos_served.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** The acceptance criterion names `.qfoto/gallery/` alone. The street maps are scripts too and lie in `.qfoto/map-cache/`, so the policy lets in both, as `qfoto serve` does and as D18 says ("from `Photos/.qfoto/`"). The library's database, settings and logs were reachable at Caixa's address (from this computer only); they are refused now. The check that keeps `.caixa` private did not mind capitals on disks that ignore them; it does now.
- **Verify:** qfoto commands, serve, documents 48 passed, and its whole suite 635 passed at ticket 04's end; Caixa's server and the gallery 34 passed; in a real browser 2 passed, with no error and nothing refused; types as before in both.

## Review

2026-12-25. Reviewed T01 and T02 against D18, D19, R10, R11 and the acceptance criteria.

- The policy goes only with the file that qfoto says is its page: another page in `Photos/`, or a person's own `index.html`, keeps the box's policy, unchanged; tested.
- A change needs the address, the origin, JSON and a box that is not read-only; the origin must be there, stricter than for Caixa's own calls.
- Changes are taken one at a time; while an import runs the gallery is told that the library is in use.

**Verdict: clean.**

## Notes

Append-only running log. Each entry dated.
