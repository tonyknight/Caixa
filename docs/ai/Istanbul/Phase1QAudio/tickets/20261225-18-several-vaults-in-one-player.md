---
id: 20261225-18-several-vaults-in-one-player
title: Several vaults in one player
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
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

- [x] Music and spoken word stand side by side; going from one to the other does not stop the sound.
- [x] A search looks in one or in all; queue, shuffle and next stay in their vault.
- [x] A vault taken out of the library opens by itself.

## Context

Requirements: D7, D31; R17.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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
- [x] done

### T02: Several vaults in the page
- Files: `page/reading.js` (new: reading a vault, out of `page.js`), `page.js`, `views.js`, `address.js`, `lists.js`, `coming.js`, `columns.js`, `bar.js`, `details.js`, `list.js`, `page.css`; `tests/browser/several.test.mjs`, `open.mjs`
- On the left the vaults, and beneath the one in view its own views and playlists. Each vault has its queue with its place and its shuffle; playing something from another vault
  leaves the first one's queue where it was, and the panel on the right shows both. Links lead into the vault something is from, also from the player.
- Verify: `node --test tests/browser/several.test.mjs tests/browser/queue.test.mjs tests/browser/browse.test.mjs`
- [x] done

### T03: Searching in one or in all, and the library's first page
- Files: `page/library.js` (new), `box.js`, `suggest.js`, `views.js`, `page.js`; `tests/browser/several.test.mjs`
- The box says where it looks. In a vault it looks there, and offers to look in all; on the library's page in all: what is found stands by vault, each with a link to all of it. The first
  page shows of each vault what one was listening to, or what is new.
- Verify: `node --test tests/browser/several.test.mjs tests/browser/search.test.mjs` and `$S/all-pages`
- [x] done

## Completion report

- **Outcome:** Vaults side by side in a folder have a page above them, made when the second one is there and kept up to date with each scan. It shows all of them in one player: on the left the vaults with their own views and playlists; the sound goes on from one to the other. Each vault has its queue, its shuffle and its place: an episode in between leaves the music where it was. A search looks in the vault one is in, or in all, and says which. Each vault still opens by itself.
- **Files:** `src/qaudio/library.py`, `pages.py` (new, out of `index.py`), `vault.py`, `cli.py`; `page/library.html`, `library.js`, `reading.js` (new), `page.js`, `coming.js`, `suggest.js`, `box.js`, `views.js`, `columns.js`, `list.js`, `page.css`; Rules section 2.
- **Errors:** A vault could be made in a folder that has vaults in it, whose files the outer one would then have taken for its own; it is refused now, and says which are there.
- **Verify:** pytest of library, vault, index, documents, cli: 40 passed; mypy clean. Page tests 67 passed; browser tests, 14 files with `several`: all passed. Light, dark and narrow pages looked at.

## Review

2026-12-25. **Verdict: minors only.** Read against D7, D31, R17 and the ticket's criteria: all met.
- Minor: a vault copied into a library by hand appears there after the next scan of any vault in it.
- Minor: the library's first page reads all vaults, one after the other, to show what one was listening to; opened at a vault, only that one is read.

## Notes

Append-only running log. Each entry dated.
