---
id: 20261225-05-the-gallery-in-caixa-s-window
title: The gallery in Caixa's window
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-02-the-photos-importer
subtasks: []
---
## Description

Caixa's server serves the gallery at the box's own address, with a policy of its own, and passes changes of albums to qfoto.

## Acceptance criteria

- [ ] The gallery opens and works at Caixa's address: photos, map, search, detail view; nothing is refused by the policy.
- [ ] Scripts are let in from `Photos/.qfoto/gallery/` only, and only for the gallery's page; the policy of every other page is unchanged.
- [ ] Albums and smart albums can be made and changed, through a call qfoto promises, with Caixa's own checks of who asks.
- [ ] Read-only: the gallery shows everything and changes nothing.

## Context

Requirements: D18, D19, R10, R11.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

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

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
