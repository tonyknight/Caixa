---
id: 20261202-02-names-match-nothing-is-guessed
title: "Names match, nothing is guessed"
type: feature
priority: medium
status: todo
created: 2026-12-02
updated: 2026-12-02
closed:
notes: ""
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

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**
- **UI review gate:**

## Notes

Append-only running log. Each entry dated.
