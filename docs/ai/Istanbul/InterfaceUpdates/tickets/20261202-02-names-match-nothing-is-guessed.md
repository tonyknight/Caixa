---
id: 20261202-02-names-match-nothing-is-guessed
title: Names match, nothing is guessed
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
- 20261202-01-the-source-named-pdf
subtasks: []
---
## Description

One identity system (R17, D23 to D27): a PDF's author is a name found for an identity, matched like any
other, and Business is a category, not a kind.

## Acceptance criteria

- [ ] `sync_authors`: an exact name or alias of an identity links the author at once; anything else, including names in the owner's organized file names, waits as a pending found name with its documents. No identity is created, and no kind or category set, automatically (D24).
- [ ] What is matched to an identity takes that identity's category and subcategory, for every category (Apple in Business gives Business; a family member's gives Family and its subcategory). If the identity has none, what is matched takes one when the identity is assigned, and follows it if it is moved (D25).
- [ ] The PDF page's and every view's grouping of documents by category follows the identity's category.
- [ ] `people.kind` is no longer set, shown or offered: no People / Businesses chips on the index, no "Is a person / business" tools (index footer, identity page), no business guessed from a company suffix in Names to match. A Business tile (the Business category or a subcategory) keeps its squarer face; the Dashboard's counts follow the category. The stored kinds stay in the database, ignored.
- [ ] The one-time clean-up (D27): returns to pending found names each identity created automatically from a PDF author that is untouched since (no category or subcategory, no messages or mail, never edited or named by hand, no name or alias given by the owner), with its documents; reports how many before changing anything (and as `--dry-run` on the command line); runs once, recorded in the change log; leaves everything the owner sorted or edited.
- [ ] Merging and renaming still refile documents as today; undo of the clean-up is not offered, the found names return to Names to match.
- [ ] Tests that pin the old author model (`tests/test_identities_authors.py`, `tests/test_documents_view.py`, `tests/test_dashboard.py`, `tests/test_service_people.py`, `web/tests/e2e-categories.test.ts` for the chips, `e2e-names.test.ts`) are changed only with the maintainer's agreement, each listed in Notes first (D18).
- [ ] Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - the index's All view with no kind chips, and the footer with a selection (no Is a person / business)
  - Names to match with a PDF author's suggestion (no business guess)
  - the clean-up's report (the command and the Needs you line)

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen (where there is one) and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R9 (superseded), R17, D24, D25, D27. Caixa: `caixa/identities/authors.py` (`sync_authors`, `match`, `follow`), `names.py`, `caixa/service.py` (`people.kind`), `caixa/dashboard.py` (`kinds`), `caixa/documents/pages.py`; Chattr: `index.js` (`kindChips`, `setKind`), `page.html`/`person.js` (kind buttons), `pages.py` (kinds). The measure of the clean-up: about 300 identities on the maintainer's box.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

Design: what is matched takes its identity's category and subcategory by lookup (a document has none of its own), so it needs no stored copy; the work is to stop creating identities and kinds, to take the kind out of the screens, and to send back what the first import created. The clean-up finds an identity made automatically by what the code leaves: not the owner, no category or subcategory, no aliases, no messages or mail, only links to documents as their author. It is applied from Names to match after the owner sees the count (the service method defaults to a dry run), and recorded.

### T01: The matching rule: an exact name or alias links; anything else waits; nothing is created
Files: `caixa/identities/authors.py` (`sync_authors`, module text), `tests/test_identities_authors.py`, `tests/test_identities_names.py` as needed
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_identities_authors.py tests/test_identities_names.py`
- [x] done

### T02: The clean-up of the identities made automatically: service, command, and a line in Names to match
Files: `caixa/identities/cleanup.py` (new), `caixa/service.py` (`identities.cleanup`), `caixa/cli.py` (`caixa identities cleanup [--dry-run]`), `tools/chattr/src/chattr/templates/index.js` (the banner in the names view), `tests/test_identities_cleanup.py` (new), `web/tests/e2e-names.test.ts`
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_identities_cleanup.py && cd web && pnpm exec vitest run tests/e2e-names.test.ts`
- [x] done

### T03: Business is a category: the kind chips, the kind tools, the suffix guess and the kind line go; a Business tile keeps its squarer face
Files: `tools/chattr/src/chattr/pages.py`, `templates/index.html`, `index.js`, `page.html`, `person.js`, `caixa/dashboard.py` (`kinds`), `caixa/service.py` (`people.kind`), `caixa/documents/pages.py`, tests that pin kinds (listed in Notes first)
Verify: `cd tools/chattr && python -m pytest -q tests && cd .. && PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_dashboard.py tests/test_service_people.py tests/test_worker_protocol.py`
- [x] done

### T04: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22)
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-names.test.ts`
- [x] done

## Completion report

- **Outcome:** A PDF author is a name found for an identity: nothing is created for it, and it waits in Names to match until it matches an identity by exact name or alias, or the owner matches it. Business is only the Business category (or a subcategory); the kind chips, "Is a person / Is a business" and `people.kind` are gone. The identities the first import made automatically are sent back to be matched by `caixa identities cleanup` (asks first; `--dry-run` says how many) or from the banner in Names to match.
- **Files:** `caixa/identities/authors.py`, `cleanup.py` (new), `caixa/service.py`, `caixa/cli.py`, `caixa/dashboard.py`, `caixa/documents/pages.py`, `view.py`, `caixa/collectors/chattr.py`; Chattr `pages.py`, `templates/index.js`, `index.html`, `tiles.html`, `page.html`, `person.js`; tests as agreed (D18) and listed in the ticket Notes.
- **Errors:** The clean-up report said "identitys" (fixed, with a test). The dashboard was one import behind after an import (fixed earlier in the round).
- **Verify:** Python suite, Chattr 940, browser 317, all green after the agreed test changes.
- **UI review gate:** Published https://claude.ai/artifact/2xv6oyBLmDJEHVWFPXxaoZ; approved by the maintainer.

## Notes

Append-only running log. Each entry dated.

### 2026-12-02
In progress (committed so the work is not lost): T01-T03 built, tests of the old model not yet changed. Built: sync_authors creates nothing and links only an exact name or alias; caixa/identities/cleanup.py with identities.automatic / identities.cleanup, caixa identities cleanup [--dry-run] [--yes], and a banner with a confirm dialog in Names to match; the kind chips, the kind footer, the Is a person / business tools, the suffix guess, people.kind and identity_kinds are gone; a Business tile (category business) has the squarer face live; the Dashboard's line counts identities and those in Business; Names to match shows the reason only. The tests that pin the old model are being listed from a full run and will be put to the maintainer before any is changed (D18).

### 2026-12-02
Gate published (https://claude.ai/artifact/2xv6oyBLmDJEHVWFPXxaoZ): All without chips, footer without kind buttons, Names to match with the clean-up banner, dry-run report. Tests changed (agreed list, D18): authors (5), names (2), dashboard (1 replaced), service_people (2 deleted), worker_protocol (people.kind removed; identities.automatic/cleanup added to the lists), undo (.data allowed), batched_pages (ignores .caixa/.data), Chattr render_pages (2). Added: CLI dry-run test; plural fix 'identities'. Python, Chattr 940, browser 317 green. Awaiting approval.

### 2026-12-02
Approved by the maintainer at the gate.
