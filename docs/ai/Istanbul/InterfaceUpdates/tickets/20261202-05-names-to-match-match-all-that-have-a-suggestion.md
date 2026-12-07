---
id: 20261202-05-names-to-match-match-all-that-have-a-suggestion
title: 'Names to match: match all that have a suggestion'
type: feature
priority: medium
status: done
plan_status: done
created: 2026-12-02
updated: 2026-12-02
closed: 2026-12-02
notes: ''
parent:
depends_on:
- 20261202-02-names-match-nothing-is-guessed
subtasks: []
---
## Description

A first import leaves many names waiting; the ones with an obvious match should take one click (R17).

## Acceptance criteria

- [ ] Names to match has **Match all that have a suggestion**; it asks first, saying how many names it will match, and matches only those whose reason is the same name, or the same without a company suffix (never "close to it", or by shared items).
- [ ] It acts on the tab chosen (All or one source), keeps one count in the sidebar, tabs, footer and Needs you, and each matched row shows its decision with Undo.
- [ ] What is matched takes the identity's category and subcategory (R17).
- [ ] Only when served; from disk nothing shows; read-only shows nothing.
- [ ] Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - Names to match with the button, its question (the count), and the rows matched with Undo

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen (where there is one) and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R17, R10. Chattr: `index.js` (the names view); Caixa: `caixa/identities/names.py`, `service.py` (`identities.match`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

Design: a name's best match carries `sure` (the same name, or the same without a company suffix). `names.match_sure` matches every waiting name of a source (or all) that is sure, one decision each, in one transaction; `identities.match.sure` (a write method; `dry_run` says how many) draws the documents like any decision and returns the names it matched. The names view shows a button with the number for the tab chosen, asks first (the dialog says how many and that close names are never matched), then shows each row decided with Undo. (Written after the code, as ticket 01's was: the maintainer asked for the remaining tickets without stops.)

### T01: `names.match_sure`, `identities.match.sure`, and the button, its question and the decided rows
Files: `caixa/identities/names.py`, `caixa/service.py`, `tools/chattr/src/chattr/templates/index.js`, `index.html`, `tests/test_names_match_sure.py` (new), `tests/test_web_server.py` (every method name can be asked for over the web), `web/tests/e2e-names.test.ts`
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_names_match_sure.py tests/test_web_server.py && cd web && pnpm exec vitest run tests/e2e-names.test.ts`
- [x] done

## Completion report

- **Outcome:** Names to match has **Match all that have a suggestion (N)**, N being the names of the tab chosen whose best match is the same name or the same without a company suffix. It asks first, saying how many; it never matches a close name or one found by shared items; each matched row shows its decision with Undo; the sidebar, tabs, footer and Needs you keep one count. What is matched takes the identity's category by lookup. It shows only in Caixa's served page (the view is not on disk or in a read-only box).
- **Files:** `caixa/identities/names.py` (`match_sure`, `sure`), `caixa/service.py` (`identities.match.sure`), Chattr `index.js` and `index.html`; tests `tests/test_names_match_sure.py`, `tests/test_web_server.py`, `web/tests/e2e-names.test.ts`, `tests/test_worker_protocol.py` (the new write method listed).
- **Errors:** The first method name had an underscore, which the web server refuses; it is `identities.match.sure`, and a test now checks every method name can be asked for over the web.
- **Verify:** The Python tests above, `web/tests/e2e-names.test.ts` and Chattr's tests pass.
- **UI review gate:** Removed by the maintainer for the remaining tickets (2026-12-02).

## Notes

Append-only running log. Each entry dated.

### 2026-12-02
Built with its tests; one worker-protocol list gained the new method. No test of today's behaviour changed.
