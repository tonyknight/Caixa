---
id: 20261210-14-every-mode-end-to-end
title: Every mode, end to end
type: chore
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on:
- 20261210-11-photos-and-videos
- 20261210-12-friends-and-followers
- 20261210-13-find-and-identity-pages
subtasks: []
plan_status: done
---
## Description

Every mode, end to end (R13): `web/tests/e2e-social.test.ts` over the Social pages from disk,
served and read-only; every script in `web.PAGE_SCRIPTS`; links that reach files; notes for Safari.

## Acceptance criteria

- [ ] `e2e-social` opens every Social page from disk, served and served read-only with no script error, checks tools only when served and not read-only, and that every link reaches a file.
- [ ] Today's end-to-end tests pass unchanged.
- [ ] The project verify command passes.

## Context

R13. `web/tests/e2e-pages.test.ts`, `e2e-readonly.test.ts`, `e2e-support.ts`, `caixa/web.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: Every Social page, in every mode
Files: `web/tests/e2e-social.test.ts` (a box with messages, Facebook and Instagram, served by `caixa serve`: every page under `Social/` opens from disk, served, and served read-only with no script error (a refused script is one); with scripts off each has its first screen and every link reaches a file that exists; the matching tools are on the Friends and Followers pages only served and not read-only; the box's index and an identity's page open too, with their Social parts).
Verify: `cd web && pnpm exec vitest run tests/e2e-social.test.ts tests/e2e-pages.test.ts tests/e2e-readonly.test.ts` and the project verify command: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && (cd tools/chattr && python -m pytest -q tests) && pnpm --dir web test && python -m mypy --python-version 3.12 caixa`
- [x] done

### T02: The packages Social imports, named as Caixa's own
Files: `caixa/requirements.py` (`PIL`, `pillow_heif` and `markupsafe` among the required modules), `pyproject.toml` (Pillow, pillow-heif and markupsafe as dependencies: they came only through Chattr and Jinja before).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_dependencies.py tests/test_diagnostics.py`
- [x] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
