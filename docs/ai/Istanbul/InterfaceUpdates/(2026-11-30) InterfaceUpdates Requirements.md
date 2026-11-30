---
release_train: Istanbul
project: InterfaceUpdates
tags:
- Release Train
- Project
hierarchy:
- Istanbul
- InterfaceUpdates
last_reviewed: 2026-11-30
focus: "The box's pages at scale and identities: a small dashboard and section pages that load their own data, the same pages from disk and with Caixa running, every source linked to identities (people, businesses, organizations), and identity pages with their filters in a left bar"
status: approved 2026-11-30
---

# InterfaceUpdates Requirements

## Overview

The box's front page and its identity pages were designed for messages. They do not scale to
400,000 items and 5,000 identities, they leave documents outside the box, and they call
businesses "people". This project replaces them with **shell and sections**. The background, the
design session of 2026-11-30 and its mockups are in the briefing,
`(2026-11-30) InterfaceUpdates.md`.

- **The dashboard:** `index.html` holds fixed-size cards and stays small whatever the box holds.
- **Section pages:** every sidebar entry is a real page, with its list in data files beside it,
  loaded when it opens and drawn only as far as the screen shows.
- **Identity pages:** every identity (person, business, organization) has one page that Caixa
  draws. Its filters (years, sources) are in a left bar, with one calendar above the entries.
- **Names found are matched:** every name an import finds that could be an identity (a PDF author,
  a tag in a file name, later a photo tag or a video's tag) is linked to an identity, made into a
  new one, or kept as a tag.
- **Two modes, one set of pages:** from disk, an heir browses, filters and finds. With Caixa
  running, the same pages turn on authoring, search inside the text, Ask and live counts.

The first ticket puts the PDFs on today's index straight after an import, so the maintainer can
work with them while the rest is built.

## Goals

1. The PDFs appear on the box's index straight after an import.
2. `index.html` is a dashboard of fixed-size cards, under 300 KB at the target scale.
3. Every sidebar entry is a section page with its own data files. No page is over 1 MB, and no data
   file over 2 MB.
4. One contract for sources ("sections"), so photos, video, audio and notes land the same way.
5. Identities have a kind (person, business, organization). PDF authors are identities, or names
   waiting to be matched. Tags in file names link to the identities they name.
6. Every identity has a Caixa-drawn page, with a left filter bar (years, sources, links, people in
   common, reset) and one calendar.
7. The same pages work from disk (Chromium and Safari) and with Caixa running, with authoring only
   when served.
8. Chattr stays independent: in a box, it hands Caixa its lists and entries as data; on its own,
   it draws its own pages as today.

## Non-goals

- New sources (photos, video, audio, Obsidian). Their sections and roles are provided for, not
  built.
- Places as an identity kind (they come with photos).
- Moving message handles into **Names to match** (D9). They keep today's naming in Unrecognized.
- Search across mail and messages, and Ask beyond documents (Stage 2). Served search covers what
  exists today: documents' full text and meaning, and identities' names.
- Presentation mode (Stage 3). The served pages take a read-only flag so it can reuse them.
- Changing how sources are imported, filed or named on disk.
- A release (after the maintainer's test of the PDF import with identities).

## Architecture

### Components

**The shell, `caixa/shell/` (new):**

- `sections.py`, **the section contract.** A section declares:
  - its key, label and group in the sidebar (`caixa`, `identities` or `collections`), and its
    order;
  - its count and its **dashboard card**: a fixed shape (count, one line, a 16-bar sparkline, up
    to three identities with the most items), so no source can grow its card;
  - its **page**: a path in the box, and how to draw it;
  - its **data**: the lists it writes as data files;
  - its **roles**: how its items link to identities;
  - its **served tools**: the service methods its page uses when Caixa is running.

  The built-in sections are:
  - Identities: All, Unrecognized and Unassigned, the four categories and their subcategories;
  - Group Texts;
  - Mail, with one section per account;
  - Documents ▸ PDF.

  Each later source registers one.
- `data.py`, **data files.**
  - A list is written as pieces of at most 2 MB, each a script: `Caixa.piece("<key>", <json>);`.
  - From disk, the page's loader adds a script tag (browsers refuse `fetch` of local files).
  - Served, the loader fetches the piece, which `connect-src 'self'` already admits, and reads the
    JSON between the wrapper's ends. The box's script policy is unchanged (D6).
  - Pieces are written only when their content changes, and remembered for reset and undo.
  - They live in a hidden `.data/` folder beside the page that uses them (D11), for example
    `People/.data/`, so Finder does not show them. `caixa serve` serves them as box files (only
    the top-level `.caixa/` is Caixa's own), and the window's file browser does not list them.
- `draw.py`, **drawing.**
  - It draws the dashboard, the section pages and the identity pages from the master and the
    sections' data.
  - It writes only what changed, by fingerprint (as the document pages do), and records every
    file in `.caixa/shell-pages.json`, so reset and undo find them.
  - It replaces Chattr's index in a box.
- `templates/` and `shell.js`.
  - One base page: the sidebar, the find box and the work bar.
  - `shell.js` holds the loader, the virtual list, the filters, find, the identity page's filter
    bar and calendar, and, when served, authoring.
  - Its hash joins the box's page scripts (`web.PAGE_SCRIPTS`), so old pages get the current
    script as today.

**Chattr (`tools/chattr`):**

- In a box (an option from Caixa), Chattr does not write `index.html`, the person pages or the
  group pages.
- Instead it gives Caixa:
  - **lists:** each person's and group's counts by source, span and handles; each mail
    conversation's account, labels, date, subject, person and count;
  - **entries:** each person's and group's entries, rendered by Chattr's own templates (messages,
    calls, voicemail, attachments, reactions, mail conversations), as data pieces per year:
    `{t, source, html}`.
- Its conversation and mail pages are unchanged and still drawn by Chattr.
- On its own, Chattr draws its own index and pages as today (its tests keep passing).

**Documents (`caixa/documents/`):**

- `PDF.html` and the year and author pages adopt the shell's base and sidebar.
- The document list becomes data pieces.
- Documents give entries for identity pages (an author's documents, and the documents naming an
  identity) and a dashboard card.

**Identities (`caixa/identities/`, new):**

- Kinds.
- Found names and matching.
- Authors folded into identities (D8).
- Item roles.
- The service methods and CLI commands for them.

**The window, `caixa serve`:**

- It serves the shell pages as box files.
- Served, `shell.js` turns on authoring through the existing RPC (`people.*`,
  `documents.authors.*`) and the new identity methods.
- A read-only flag (for presentation mode later) hides authoring.

### Data model

**Migration 8 (master):**

- `people.kind TEXT NOT NULL DEFAULT 'person' CHECK (kind IN ('person', 'business',
  'organization'))`. The table keeps its name; the pages say *identities*.
- `item_people.role` gains `author` and `named` (a name in a file name or a tag). The CHECK is
  rebuilt, and existing rows keep their roles. Documents' authors move from `sender` to `author`.
- `found_names`, every name an import found that could be an identity:
  - its own columns: `id`, `name`, `normalized`;
  - `source`: `author`, `filename_tag`, and later `photo_tag`, `video_tag`, `handle`;
  - `status`: `pending`, `matched` or `tag`;
  - `person_id` (when matched), and `decided_at`.
- `found_name_items (found_name_id, item_id, role)`: which items each name came from, so a
  decision links them all at once.
- `authors.person_id` is kept, and becomes how a document's author is an identity (D8). An
  author's folder name follows its identity's name.

**Lessons remembered:** a match adds the found name as an alias of the identity (`aliases`, kind
`name`, with the source as its service). A later import finds it and links by itself. "Just a tag"
is remembered too, so the name is not offered again.

**Data files** (in each section's `.data/` folder, D11):

- **Identities:** one list of every identity: name, kind, category, subcategory, counts by source,
  span, initials. About 160 bytes each, so 5,000 identities make about 0.8 MB, in pieces.
- **Mail:** by account and year.
- **Group Texts:** the groups.
- **Documents:** the list by year.
- **Identity pages:** each identity's entries by year and source.
- **Find:** a name, alias, title and tag index, split by first letters.

### Key flows

1. **A PDF import (ticket 1, on today's index).**
   - Documents are filed and read.
   - Then today's index is redrawn alone (Chattr's `publish_index` with Caixa's links), so
     **Documents ▸ PDF** shows at once. The same happens after corrections, when the pages are
     updated.
2. **An import (the shell).**
   - The collector files its items.
   - Identities and found names are updated.
   - Each section whose content changed writes its data and its page.
   - The identity pages touched are redrawn, and the dashboard last.
3. **Opening from disk.**
   - The dashboard shows from its own HTML.
   - Opening a section draws the first screen from HTML; the loader adds the section's pieces and
     the virtual list takes over.
   - With scripts off, the first page of each list and every link still work.
4. **Served.**
   - The same page, opened through `/box/`, sees Caixa (`/api/caixa/status`).
   - It loads its pieces by fetch and turns on authoring, live counts, search inside the text and
     Ask.
   - Changes are saved at once and drawn at **Update the pages**, as today.
5. **A PDF author.**
   - **From an organized file name:** the author becomes an identity at once. It is a business,
     or the person of that name when one exists (D8).
   - **Found by the model:** the author becomes a found name, `pending`. The document is filed
     under the author's name as today.
   - **When the found name is matched or made new:** the author is linked to the identity, the
     documents are linked with the role `author`, and the folder follows the identity's name.
6. **A tag in a file name.**
   - When it matches an identity's name or alias, the item is linked to it with the role `named`.
   - Otherwise it is a found name with the source `filename_tag`. Such tags are listed by count in
     their own tab, with **Just a tag** as the usual choice. They do not count in **Needs you**.
7. **An identity page.**
   - **The left bar:** name, kind and category; the years and sources with counts; how the
     identity is linked (by role); people and groups in common; reset.
   - **The calendar:** one week-by-week row per chosen year, or every year.
   - **The entries:** loaded by year as chosen, merged by time across sources, and filtered by
     source.
   - With scripts off, the latest year's entries are in the HTML.

## Requirements

### R1. The PDFs on today's index

- After a PDF import, and after document changes are drawn, the box's index shows
  **Documents ▸ PDF (n)**. No message import or full redraw is needed.

### R2. The section contract

- A section declares the items listed under Components. The built-in sections are registered.
- Adding a section needs no change to the shell's code beyond registering it. A test registers a
  stand-in section and finds it in the sidebar, on the dashboard and on its page.

### R3. Data files and the loader

- Pieces are at most 2 MB, written only when changed, and recorded for reset and undo.
- They sit in a hidden `.data/` folder beside the page that uses them (D11).
- From disk they load by script tag; served, by fetch, under the box's current policy.
- A missing or damaged piece is named in the page, and the rest of the page works.
- The virtual list keeps about 500 entries in the page at most, however long the list.

### R4. The dashboard

- `index.html` holds:
  - the sidebar;
  - the find box;
  - four totals: items, identities, size on disk, years;
  - one timeline by source across the years;
  - one card per section, every card the same size, with dashed cards for sources not yet
    imported;
  - **Identities** by category and kind;
  - **Needs you**: names to match, identities to sort, documents to review, authors to confirm,
    with buttons only when served;
  - **Recently added**: the last five imports, from the master's `imports` table, each with its
    source, date and counts (D13).
- It is under 300 KB at the target scale and holds no per-identity or per-item list.

### R5. The sidebar

- **Caixa:** All, with Unrecognized and Unassigned under it.
- **Identities:** Family, Friends, Business, Acquaintances and their subcategories, as today.
- **Collections:** Group Texts, Mail with its accounts, Documents ▸ PDF, and later sources.
- Counts on every entry, the same on every shell page.
- Served, the categories and subcategories accept dropped identities, as today.

### R6. Identities pages

- All, Unrecognized, Unassigned, each category and each subcategory are views of one page,
  `People/People.html`, chosen by the address (`People/People.html#family`, D12), with one data
  set. Each view shows:
  - tiles from the identities data;
  - a filter by name, handle or alias;
  - kind chips: All kinds, People, Businesses, Organizations;
  - sorting by name, most items or latest;
  - a letter rail.
- Served, everything today's index does still works:
  - select, with ⌘-click, Shift and a box drawn around tiles;
  - move to a category or subcategory, by drag or by the buttons;
  - merge by drag; rename; delete;
  - name Unrecognized handles;
  - add, rename and remove subcategories;
  - the work bar and **Update the pages**.

  Also, **set the kind** of the selected identities.

### R7. Collections pages

- **Group Texts:** the groups as tiles.
- **Mail:** a page per account (in `Mail/`, D10), with its labels as filters and its conversations
  in a virtual list, newest first.
- **Documents ▸ PDF:** `PDF.html` in the shell, as today but with its list from data pieces.
- None of these lists is in `index.html` any more.

### R8. Identity pages

- Every identity has a page at `People/<Name>/<Name>.html`, drawn by Caixa, PDF-only identities
  included.
- **The left bar:**
  - the identity's name, kind and category;
  - **Years**: a toggle per year with its count, and **All**;
  - **Sources**: a toggle per source with its count, and **All**;
  - **How they are linked**: counts by role;
  - **In common**: groups and identities with the most items shared;
  - **Reset filters**.
- **The main area:**
  - the active filters as chips, with **Reset**;
  - one calendar that follows the filters: a week-by-week row for each chosen year, or every year;
    a click on a day goes to it;
  - the entries of every source, merged by time and grouped by day.
- Any combination of years and sources can be chosen. The page's address remembers it, so a link
  can share it.
- Served: rename, merge, names and handles, kind, and category.

### R9. Identities, authors and tags

- **Kinds:** every identity has a kind; new identities from messages are persons; a business or
  organization is set by the owner, or by D8.
- **Authors in organized file names** become identities at once (D8). Model-found authors become
  found names until matched.
- **Matching an author** links its documents with the role `author`. The folder follows the
  identity's name, recorded as a move for undo. Renaming or merging the identity refiles its
  documents.
- **Tags in file names:** a tag matching an identity links the item with the role `named`; others
  become found names (`filename_tag`).
- **Lessons:** a decision (match, new identity, just a tag) is remembered and applied at the next
  import.
- **Author knowledge** (`.caixa/author-knowledge.json`) stays as it is. A match also records the
  accepted name there.

### R10. Names to match (served)

- A page, from **Needs you** and from Caixa ▸ Unrecognized, lists the pending found names:
  - each name, where it came from, and how many items;
  - its best match and why (the same name normalized, an alias, a name with the company suffix
    removed such as "SA" or "Lda", or the names that occur together with it);
  - **Match**, **Another…**, **New identity** (with its kind), **Just a tag**, and undo.
- It has tabs by source.
- There is a CLI for the same: `caixa identities names`, `… match`, `… new`, `… tag`.

### R11. Find and search

- From disk, find matches names, aliases, titles and tags from the find index, loading only the
  pieces for the letters typed.
- Served, the same box also searches inside documents (the existing full-text and meaning search),
  and shows results by section.

### R12. Two modes

- Every shell page works from `file://` in Chromium and Safari, and through `caixa serve`.
- Authoring appears only when served and not read-only.
- With scripts off, every link works and each list shows its first page.

### R13. Chattr in a box

- With Caixa's option, Chattr writes its lists and its per-year entries as data, and not its index,
  person or group pages.
- Without it, Chattr behaves as today.
- Chattr's conversation and mail pages are unchanged.

### R14. Existing boxes

- The first redraw after updating writes the shell and removes Chattr's old index, person and
  group pages that the shell replaces.
- Only files Caixa recorded are removed.
- Undo and reset know the new files.

### R15. Non-functional

- Size budget, a design target at the target scale (400,000 items, 5,000 identities):
  - `index.html` under 300 KB;
  - any page under 1 MB;
  - any data piece under 2 MB.

  In this project it is checked on the synthetic family's box: `index.html` holds no per-identity
  or per-item list, and pieces are split at 2 MB. Tests at the full scale come later (D14).
- Performance:
  - a redraw after one change writes only what that change touches;
  - opening a section draws its first screen within a second from disk, on the maintainer's Mac.
- No page text in logs. The data files hold no more than the pages show.
- Accessibility: real buttons and links, keyboard use for the filters and the virtual list, and
  contrast as today's Nord palette.

## Acceptance criteria

- [ ] After a PDF import, `index.html` links **Documents ▸ PDF** with its count, with no message
      import.
- [ ] `index.html` holds no per-identity or per-item list, and a list larger than 2 MB is split
      into pieces of at most 2 MB in its section's hidden `.data/` folder.
- [ ] Every card on the dashboard has the same size whatever the counts. A box with only PDFs, or
      only mail, still shows every section's card.
- [ ] The sidebar shows Caixa (All, Unrecognized, Unassigned), Identities and Collections, with the
      same counts on every shell page.
- [ ] A stand-in section, registered in a test, appears in the sidebar, on the dashboard and on its
      own page.
- [ ] The All page of 5,000 identities scrolls with no more than about 500 tiles in the page, and
      filters by name, alias and kind.
- [ ] Served, every authoring action of today's index works on the identities pages, and an
      identity's kind can be set.
- [ ] Mail is listed per account in `Mail/`, and `index.html` holds no mail list.
- [ ] `PDF.html` and the author pages share the shell's sidebar.
- [ ] Every identity, PDF-only ones included, has a page with the left bar. Years and sources
      combine, the calendar follows, Reset restores all, and the address keeps the choice.
- [ ] An author from an organized file name is an identity after import. A model-found author is a
      pending found name. Matching it links its documents with the role `author`, and moves its
      folder (undoable).
- [ ] A tag in a file name that matches an identity links the item to it with the role `named`.
- [ ] **Names to match** offers the best match with a reason. Match, new identity and just a tag
      each work and can be undone. The next import applies the decision by itself.
- [ ] From disk, find returns identities, documents and tags by name; served, it also searches
      inside documents.
- [ ] Every shell page opens from `file://` in Chromium and through `caixa serve`, with authoring
      only when served. With scripts off, links and first pages work.
- [ ] Chattr on its own draws its own index and pages, and its tests pass.
- [ ] An existing box, after updating, is redrawn as the shell, and only recorded files are
      removed.

## Testing requirements

- **Per ticket:** the ticket's own tests, plus the suites of the code it touches: `python -m pytest
  -q <files>` (with `PYTHONUNBUFFERED=1`), `pnpm --dir web test -- <files>` when `web/` changes,
  and `python -m mypy --python-version 3.12 caixa` before every commit (the baseline is 8 errors;
  no new ones).
- **Project verify command, at the end and when the maintainer asks** (about ten minutes):
  `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && pnpm --dir web test && python -m mypy
  --python-version 3.12 caixa`.
- **Scale:** tests at the full target scale (400,000 items, 5,000 identities) are not part of this
  project (D14). The size rules are tested on the synthetic family's box, with a list made large
  enough to need several pieces.
- **Browser tests:**
  - the shell's JavaScript (loader, virtual list, filters, calendar, find) is unit-tested in
    vitest;
  - end-to-end in Chromium (Playwright, `--trace off`): pages from `file://` and through
    `caixa serve`, authoring on the identities pages, the identity page's filters, Names to match;
  - Safari by the maintainer, recorded in the testing guide.
- **Chattr:** its own tests, with and without Caixa's option.
- **Fixtures:** the synthetic family only, with organized PDF names whose authors and tags name
  family members and invented businesses. No real data is ever committed.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification passed (RED, then GREEN)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] The ticket's tests and the suites it touches pass; mypy shows no new errors
- [ ] The built window is rebuilt and committed when `web/src` changed
- [ ] The author and committer are the maintainer (repo-local identity, checked after any
      restart); AI assistance is credited with a `Co-Authored-By` trailer
- [ ] No documentation only in an agent-specific location
- [ ] No personal data, real documents, secrets or generated databases staged
- Commit message: `{ticket-id} {task-id}: {title}`
- **Branches:** tickets are committed on `2026-Istanbul/InterfaceUpdates`; the branch is merged
  into `working` when the project is done; `main` is production only.

## Tasks Breakdown

1. **The PDFs on today's index:** redraw the index alone after a PDF import and after document
   changes (R1).
2. **Migration 8:** identity kinds, the `author` and `named` roles, found names (Data model).
3. **Authors as identities:** organized-name authors become identities; model-found authors become
   found names; matching links documents and refiles (R9).
4. **Tags in file names:** links to matching identities, and found names for the rest (R9).
5. **Found names, service and CLI:** list, best match with reason, match, new, tag, undo, lessons
   at import (R10).
6. **The section contract and the shell's drawing:** registry, fingerprinted writes, the record for
   reset and undo, `shell.js` among the page scripts (R2, R14).
7. **Data files and the loader:** pieces, script tag or fetch, the virtual list (R3).
8. **Chattr in a box:** lists and per-year entries as data; no index, person or group pages with
   Caixa's option (R13).
9. **The base page and sidebar:** Caixa, Identities, Collections, counts (R5).
10. **The dashboard:** cards, timeline, Needs you, Recently added (R4).
11. **Identities pages:** All, Unrecognized, Unassigned, categories and subcategories, with filter,
    kinds, sorting and the letter rail (R6).
12. **Authoring on the identities pages:** today's index tools ported to the shell, plus setting
    the kind (R6).
13. **Group Texts and Mail sections:** mail per account in `Mail/` (R7).
14. **Documents ▸ PDF in the shell:** sidebar, base page, data pieces, document entries for
    identity pages (R7, R8).
15. **The identity page:** the left bar, the calendar, entries merged by time, filters and reset,
    the address (R8).
16. **Identity page authoring:** rename, merge, names and handles, kind, category (R8).
17. **Names to match, the page** (R10).
18. **Find and search:** the find index from disk; documents search when served (R11).
19. **Existing boxes:** the move to the shell on the first redraw, with undo and reset (R14).
20. **Two modes, end to end:** `file://` and served in Chromium, scripts off, the read-only flag
    (R12).
21. **Documentation:** README, the box README, `docs/Documentation/Collector.md`, a new section on
    adding a source (the section contract), the testing guide, Development.md.

Tickets 1–5 come first. They let the maintainer test the PDF import with identities on today's
pages, while the shell (6–20) is built.

## Risks and assumptions

- **Chattr's split.** Chattr's person and group pages give way to data in a box. Chattr's own
  tests must keep both paths, and conversation pages must still link back to the right identity
  page.
- **Identity pages need scripts beyond the latest year.** From disk with scripts off, an identity
  page shows its latest year only (D7). This is accepted; every link still works.
- **Porting today's index authoring.** About 1,000 lines of tested behaviour in Chattr's
  `index.js` move into the shell. The end-to-end tests of today's index become the shell's, so
  nothing is lost.
- **Rendered entries in data.** Entries are rendered by Chattr's and Caixa's templates, which
  escape everything a message says. The pieces are inserted as that HTML, never built from raw
  text.
- **Safari from disk.** Script-tag loading from `file://` is assumed to work in Safari, as it does
  in Chromium. This is checked early, in ticket 8, on the maintainer's Mac.
- **Redraw time.** 5,000 identity pages must not all redraw on each change. Fingerprints keep
  redraws to the pages a change touches.
- **Authors at once (D8).** About 1,600 organized-name authors become identities, mostly
  businesses. Merging duplicates (`Banco Atlântico` and `Banco Atlântico SA`) is left to Names to
  match and merge.

## Decisions

- **D1 (2026-11-30): shell and sections.** A dashboard of fixed-size cards; each sidebar entry a
  section page with its data beside it; the same pages from disk and served.
- **D2: sidebar names.** **Caixa** (All, Unrecognized, Unassigned), **Identities** (the four
  categories), **Collections** (Group Texts, Mail, Documents ▸ PDF, later sources). "Groups"
  becomes **Group Texts**; "Conversations" is retired.
- **D3: identities, not people.** Identities have a kind (person, business, organization; places
  later). The `people` table keeps its name.
- **D4: Caixa owns the shell.** Chattr hands its lists and entries as data in a box, and stays
  independent on its own.
- **D5: the first ticket** puts the PDFs on today's index, in this project.
- **D6: data files are scripts.** They load by script tag from disk and by fetch when served,
  under the box's current script policy.
- **D7: Caixa draws every identity page** as a shell (left bar, calendar), with each source's
  entries per year as data. PDF-only identities get pages; large pages stay small.
- **D8: authors.** Authors from the owner's organized file names become identities at once, as a
  business unless a person of that name exists. Model-found authors wait as found names.
- **D9: handles later.** Names to match covers authors and tags in file names now. Handles,
  photo tags and video tags join it later, through the same table.
- **D10: sections beside their content.**
  - `People/People.html` (identities), with the categories and subcategories as views of it;
  - `Groups/Group Texts.html`;
  - `Mail/<account>/<account>.html` (a new top-level `Mail/` folder for the account pages; the
    mail itself stays with its people);
  - `Documents/PDF/PDF.html`.

  Each section's data files sit beside its page.
- **D11: a hidden `.data/` folder** beside each section page holds its data files (for example
  `People/.data/`), out of sight in Finder.
- **D12: categories are views.** All, Unrecognized, Unassigned, the categories and subcategories
  are views of `People/People.html`, chosen by the address.
- **D13: Recently added** shows the last five imports.
- **D14: no full-scale tests in this project.** The size budget is the design target; tests at
  400,000 items and 5,000 identities come later.
- **D15 (2026-11-30, the maintainer): long jobs always use several workers**, wherever the work
  can be shared out: as many at once as the Workers setting (up to 12). Work that waits on a model,
  the network or the disk is never done one item at a time; what must stay serial (the database,
  moving files, the session log) is saved on one thread as each answer comes
  (`caixa.parallel.in_parallel`). First applied to reading and embedding documents (hot fix
  `20261130-22`).

## Open questions

None at the time of writing. Questions that come up while building are brought to the maintainer,
and their answers recorded under Decisions.
