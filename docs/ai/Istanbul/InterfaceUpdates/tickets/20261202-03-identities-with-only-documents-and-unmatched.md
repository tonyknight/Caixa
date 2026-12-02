---
id: 20261202-03-identities-with-only-documents-and-unmatched
title: Identities with only documents, and unmatched names, on the index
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

The index lists every identity, whatever its sources, and an unmatched name from any source is in
Unrecognized with the same tools (R17, D23, D26). It starts with a **spike**: how Chattr, which draws
tiles and pages from messages, draws an identity with none. If the spike is not small, the design is
brought back to the maintainer before more is built.

## Acceptance criteria

- [ ] A program using Chattr passes it the identities it knows that have no messages (`overview`), and Chattr draws their tiles in All, Unassigned and their category, counted in the sidebar, in the filter, sort and letter rail, with their items by source in the hover (PDF among them).
- [ ] Their identity page is the same page (R8), the documents being its entries (dated, under PDF), with the left bar, calendar, chips and tools as for any identity.
- [ ] A pending PDF name is a tile in Unrecognized: name, its documents counted, the naming field (type to match an identity or name a new one), drag onto a person to merge, and a page listing its documents; matching it moves its documents to the identity and the identity's category follows.
- [ ] Dragging an identity (with or without messages) onto another merges them (`people.merge`), refiling documents as today.
- [ ] The sidebar counts, the Dashboard's numbers and the identity tiles agree with each other; every number is what the page it leads to shows.
- [ ] The index stays small: these tiles come from the data pieces like the others (R3).
- [ ] Tests that pin the old model are changed only with the maintainer's agreement, listed in Notes first (D18).
- [ ] Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - All with identities that have only documents (and their hover)
  - an identity's page that lists only documents
  - Unrecognized with a PDF name: the naming field with suggestions, then matched, and the category it takes
  - Unassigned and Business counts in the sidebar beside the tiles

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen (where there is one) and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R17, D23, D26. Chattr: `render.py` (`PageSpec`, `Renderer.pages`), `pages.py` (`_card`, `_index`, `render_pages`), `templates/page.html`, `index.js`. Caixa: `caixa/dashboard.py`, `caixa/documents/people.py` (`person_links`), `caixa/identities/names.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

Spike result (read the code, nothing built): small, no redesign. Chattr plans pages from messages (`Renderer._plan`), but a page with no messages already exists in one case (someone met only in mail), a person's page already draws documents as entries from `page_links`, and the page script does not read the messages. What breaks for an identity with no messages is only `_card` and `_message_page` (both take the first and last message) and the worker processes (they rebuild the plan from the database). So Chattr gets one generic input, `extra_people` (`[{title, handles}]`: identities the program knows that the conversations do not show), added to the plan after the messages' pages and passed to the workers; a title that already has a page is skipped. Documents are counted in each tile and in the page's total, so a tile's number is what its page shows.

An unmatched PDF name is the same input with `handles = [{service: "PDF", identifier: <name>}]` and no identity: the tile is Unrecognized like an unnamed handle, and the index's existing naming field, drag-to-merge and delete work on it unchanged because they act on `handles` (`people.link`, `people.join`, `people.delete`). Caixa gives `people.link` and `people.join` the service `PDF`: the handle is a found author name, so linking it matches it (making the identity when the name is new), which files its documents and gives them the identity's category. `index.js` is not changed except that a tile's naming result needs the page address.

Which identities are passed: the people (not the owner) with at least one linked document, and every pending author name; each goes to Chattr only if it has no messages page. Identities with nothing at all are not drawn (there is nothing to open).

Tests that pin the old model (to be agreed first, D18): `tools/chattr/tests` that count a page's `total` or a tile's items (documents are now counted in them); any Caixa test that counts pages.

### T01: Chattr draws an identity that has no messages: `extra_people`, its tile, its page, in the workers
Files: `tools/chattr/src/chattr/render.py` (`Renderer.add_people`, `PageSpec.extra`), `pages.py` (`_card`, `_message_page`, `_named`, `_handles`, `render_pages`, `_draw_share`, `_draw_in_workers`), `tools/chattr/src/chattr/commands.py` (`publish` passes `extra_people`), `tools/chattr/tests/test_extra_people.py` (new)
Verify: `cd tools/chattr && python -m pytest -q tests/test_extra_people.py tests`
- [x] done

### T02: Documents are counted in every tile and in the page total, by source (PDF among them), so the two agree
Files: `tools/chattr/src/chattr/pages.py` (`_card` from `page_links`, the page's `total`, `first` and `last`), the tests that count items (agreed first, in Notes), `tools/chattr/tests/test_extra_people.py`
Verify: `cd tools/chattr && python -m pytest -q tests`
- [x] done

### T03: Caixa passes them: identities with documents and no messages, pending author names as PDF handles, and their documents on their pages
Files: `caixa/documents/people.py` (`extra_people`, `person_links` for pending names), `caixa/collectors/chattr.py` (`_publish`, `refresh`), `caixa/dashboard.py` as needed, `tests/test_extra_people.py` (new)
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_extra_people.py tests/test_chattr_collectors.py`
- [x] done

### T04: Naming or merging a PDF name works like a handle: `people.link`, `people.join` and `people.delete` with the service `PDF`
Files: `caixa/service.py`, `caixa/identities/names.py` (a found name by author name), `tests/test_service_people.py` (new tests only), `web/tests/e2e-names.test.ts`
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_service_people.py tests/test_identities_names.py && cd web && pnpm exec vitest run tests/e2e-names.test.ts`
- [x] done

### T05: The numbers agree and the index stays small: sidebar, Dashboard and tiles; a big box with thousands of these tiles
Files: `tests/test_dashboard.py`, `tools/chattr/tests/bigbox.py`, `web/tests/e2e-big.test.ts`
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_dashboard.py && cd web && pnpm exec vitest run tests/e2e-big.test.ts`
- [x] done

### T06: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22)
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-names.test.ts`
- [x] done

## Completion report

- **Outcome:** Every identity is on the index whatever its source. Chattr draws identities with no messages (`extra_people`): tile, page, documents as entries. Documents are counted in every tile and page total, by source. An unmatched PDF name is an Unrecognized tile that is named, merged or kept like a handle (`people.link`, `people.join` and `people.delete` with the service `PDF`).
- **Files:** Chattr `render.py` (`Renderer.add_people`), `pages.py` (`_card`, `_message_page`, `_extra_people`, workers), `templates/index.js` (delete guard); Caixa `documents/people.py` (`extra_people`, `identity_documents`, `person_links` for pending names, `link_documents(announce)`), `dashboard.py`, `service.py`, `collectors/chattr.py`; tests `tools/chattr/tests/test_extra_people.py`, `tests/test_extra_people.py`, `tests/test_service_pdf_names.py`, `web/tests/e2e-names.test.ts`.
- **Errors:** Matching a PDF name left its page undrawn after the first Update and one change waiting (documents were linked after the pages were drawn); the job now links them first.
- **Verify:** Python (areas touched) 576, Chattr 950, browser (categories, people, browse, documents, names, find, big) all green; no existing test changed.
- **UI review gate:** Published https://claude.ai/artifact/18kyRoAtyd3enbeTX6zK4i; approved by the maintainer.

## Notes

Append-only running log. Each entry dated.

### 2026-12-02
Spike done by reading the code: small, no redesign (see the plan). One generic Chattr input, extra_people; an unmatched PDF name is the same input with a PDF handle, so the index's naming field, drag-to-merge and delete work unchanged. Documents are now counted in tiles and page totals, which may touch Chattr tests that count items; they will be listed here for agreement before any is changed.

### 2026-12-02
Gate published (https://claude.ai/artifact/18kyRoAtyd3enbeTX6zK4i): All before and after with the hover, Business, an identity's page that lists only documents, Unrecognized with a PDF name and its naming field. No existing test was changed. Also fixed while building the gate: matching a PDF name links its documents before the pages are redrawn (one Update the pages is enough, nothing left waiting). Known limits, for the maintainer: an identity with nothing at all is not drawn; a box with no messages or mail at all has no people index to draw these tiles on (a PDF-only box). Python (areas touched) 576, Chattr 950, browser (categories, people, browse, documents, names, find, big) green. Awaiting approval.

### 2026-12-02
Approved by the maintainer at the gate.
