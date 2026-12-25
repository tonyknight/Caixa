---
id: 20261225-18-several-vaults-in-one-player
title: Several vaults in one player
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-16-the-texts-templates-and-pictures
- 20261225-17-shows-and-episodes
subtasks: []
---
## Description

The page above the vaults.

## Acceptance criteria

- [ ] Music and spoken word stand side by side; going from one to the other does not stop the sound.
- [ ] A search looks in one or in all; queue, shuffle and next stay in their vault.
- [ ] A vault taken out of the library opens by itself.

## Context

Requirements: D7, D31; R17.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

Each vault stays whole in itself. The page above them (`<library>/index.html`) is the same page as a vault's, with its own copy of the
scripts, and reads `<library>/.qaudio/library.js`: the folders of the vaults beside each other. In the page every vault is a `Store`
that now has its own search, playlists, suggestions and queue; the page knows which one is *in view* and which one *sounds*. The
address names the vault by its folder (`#vault=Radio&show=…`); without one, all vaults are meant. A vault's index is read when it is first
opened or searched, and by the library's first page one after the other, after the first drawing.

### T01: The library's page on disk
- Files: `src/qaudio/library.py`, `index.py`, `vault.py`, `telling.py`, `cli.py`, `page/library.html`, `tests/test_library.py`, Rules section 2
- With every writing of a vault's index the page above is written too, when the folder around has two vaults or already has that page; never in the
  home folder, nor where another program keeps its library. Someone's own `index.html` keeps its name (`qaudio.html` then). A vault cannot be made in a
  library itself: the message names the vaults that are there.
- Verify: `python -m pytest -q tests/test_library.py tests/test_vault.py tests/test_index.py tests/test_documents.py`
- [ ] done

### T02: Several vaults in the page
- Files: `page/reading.js` (new: reading a vault, out of `page.js`), `page.js`, `views.js`, `address.js`, `lists.js`, `coming.js`, `columns.js`, `bar.js`, `details.js`, `list.js`, `page.css`; `tests/browser/several.test.mjs`, `open.mjs`
- On the left the vaults, and beneath the one in view its own views and playlists. Each vault has its queue with its place and its shuffle; playing something from another vault
  leaves the first one's queue where it was, and the panel on the right shows both. Links lead into the vault something is from, also from the player.
- Verify: `node --test tests/browser/several.test.mjs tests/browser/queue.test.mjs tests/browser/browse.test.mjs`
- [ ] done

### T03: Searching in one or in all, and the library's first page
- Files: `page/library.js` (new), `box.js`, `suggest.js`, `views.js`, `page.js`; `tests/browser/several.test.mjs`
- The box says where it looks. In a vault it looks there, and offers to look in all; on the library's page in all: what is found stands by vault, each with a link to all of it. The first
  page shows of each vault what one was listening to, or what is new.
- Verify: `node --test tests/browser/several.test.mjs tests/browser/search.test.mjs` and `$S/all-pages`
- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
