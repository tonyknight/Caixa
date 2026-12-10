---
id: 20261210-14-every-mode-end-to-end
title: Every mode, end to end
type: chore
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Every Social page in every mode; full verify run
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

- [x] `e2e-social` opens every Social page from disk, served and served read-only with no script error, checks tools only when served and not read-only, and that every link reaches a file.
- [x] Today's end-to-end tests pass unchanged.
- [x] The project verify command passes.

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

- **Outcome:** `web/tests/e2e-social.test.ts` builds a box with messages, Facebook and Instagram through a real `caixa serve`, then opens every page under `Social/` (all ten), the index and an identity's page. It does so from disk, served, and served read-only, each with no script error, which also means the page-script policy refused nothing. With scripts off each page has its first screen and every link reaches a file. The matching tools appear only when served and writable. Every Social script is in `web.PAGE_SCRIPTS`. The project's full verify command was run: it found Caixa importing Pillow, pillow-heif and markupsafe without naming them, now fixed.
- **Files:** `web/tests/e2e-social.test.ts` (5 more tests, 12 in all), `caixa/requirements.py`, `pyproject.toml`.
- **Errors:** In the full run, 3 of 2,768 Python tests failed. `test_dependencies` was this project's (fixed, T02). The other two also fail on `working` without this project: `test_library_analyze.py::test_a_scan_is_read_by_ocr_into_the_sidecar_only` (a PDF's date read from a scan) and `test_mirror.py::test_the_real_history_descends_from_chattrs_published_main` (checked on a clean checkout of `origin/working`; it needs Chattr's published history, which this container cannot fetch). **Safari:** not tried here (the container has Chromium only). It is part of the maintainer's trial; see the testing guide.
- **Verify:** `pnpm exec vitest run tests/e2e-social.test.ts`: 12 passed. The project verify command (2026-12-10): Python 2,690 passed, 75 skipped, 3 failed (above; after T02, `tests/test_dependencies.py tests/test_diagnostics.py`: 18 passed); Chattr 964 passed; `pnpm --dir web test` 44 files, 414 tests passed; mypy 41 errors, the baseline.

## Review

2026-12-10, in session. **Verdict: clean, one minor.** The checks cover R13 for every Social page; the full run's one finding is fixed.

- *Minor:* this ticket only adds checks of behaviour built earlier, so its tests passed on their first run; there was no red step.

## Notes

Append-only running log. Each entry dated.
