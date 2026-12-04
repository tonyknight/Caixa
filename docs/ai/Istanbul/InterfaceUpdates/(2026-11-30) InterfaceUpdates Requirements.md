---
release_train: Istanbul
project: InterfaceUpdates
tags:
- Release Train
- Project
hierarchy:
- Istanbul
- InterfaceUpdates
last_reviewed: 2026-12-02
focus: "The approved design applied onto the box's existing pages (Chattr's index and person pages, Caixa's document pages): a dashboard of fixed-size cards, the sidebar regrouped, identities with kinds, identity pages with their filters in a left bar and one calendar, Names to match, find, and an index that stays small, from disk and with Caixa running"
status: approved 2026-11-30; refactored 2026-12-01 (built onto Chattr's pages, UI review gates); round two (one identity system, R17, R18, D23–D28) built and closed 2026-12-02
---

# InterfaceUpdates Requirements

## Overview

The box's index and identity pages were designed for messages. They do not scale to 400,000 items
and 5,000 identities, they leave documents apart, and they call businesses "people". This project
applies the design approved on 2026-11-30 (the briefing, `(2026-11-30) InterfaceUpdates.md`, and
its mockups) **onto the pages the box already has**:

- **Chattr's index** (`index.html`) opens on a dashboard of fixed-size cards, with its sidebar
  regrouped as Caixa, Identities and Collections, its identities with kinds, and its long lists
  loaded as data so it stays small.
- **Chattr's person pages** get their filters in a left bar (years, sources, links, in common,
  reset) and one calendar above the entries, with documents among the entries.
- **Caixa's document pages** follow the mockup: one heat map, filter buttons, search, the box's
  sidebar.
- **Names to match** and **find** are added in the same look.

Everything the pages do today keeps working: the categories and their chevrons and colours,
selection, drag and drop, merging, naming handles, the work bar, the pause while Caixa works.

**Refactored on 2026-12-01.** The first version of these Requirements replaced Chattr's pages
with a new "shell" (`caixa/shell/`). That was withdrawn; the briefing's *What went wrong* says why.
Tickets 01–05, 22 and 23 stand as built.

## Goals

1. The PDFs appear on the box's index straight after an import. *(Done: ticket 01.)*
2. The index opens on a dashboard of fixed-size cards and stays under 300 KB at the target scale.
3. The sidebar is grouped as Caixa, Identities and Collections, on the index and on the document
   pages, keeping today's chevrons, colours and drag and drop.
4. Identities have a kind (person or business). PDF authors are identities, or names
   waiting to be matched. Tags in file names link to the identities they name. *(Done: tickets
   02–05.)*
5. Every identity's page has a left filter bar (years, sources, links, in common, reset) and one
   calendar, with documents among its entries.
6. The PDF page has one heat map and filter buttons instead of folded years.
7. Names to match lists the found names as the mockup's table: Match, one text field to merge into
   an existing identity or create a new one, and Undo.
8. Find works from disk (names, titles, tags) and, served, inside documents.
9. The same pages work from disk (Chromium and Safari) and with Caixa running, with tools only when
   served and not read-only.
10. Chattr stays independent: what it gains works on its own; what is Caixa's comes through the
    hooks Caixa already uses.

## Non-goals

- A new frame or subsystem for the pages ("shell"). The existing pages are extended.
- New sources (photos, video, audio, Obsidian). Room is left for them in the code, never on the
  screen.
- Places as an identity kind (they come with photos).
- Moving message handles into Names to match (D9). They keep today's naming in Unrecognized.
- Search across mail and messages, and Ask beyond documents (Stage 2).
- Splitting very large person pages into per-year data. They stay as Chattr draws them; this is
  noted under Risks for later.
- Presentation mode (Stage 3). The read-only flag hides the tools so it can reuse the pages.
- Changing how sources are imported, filed or named on disk.
- A release (after the maintainer's test of the PDF import with identities).

## Architecture

### What exists, and how it is extended

**Chattr (`tools/chattr`)** draws the box's index (`templates/index.html`, `index.js`), its person
and group pages (`page.html`), its conversation and mail pages. Caixa already passes it:

- `categories` and `subcategories` (who is in which category), from the master;
- `links`: groups of sidebar links (today, **Documents ▸ PDF (n)**);
- `page_links`: links for a person's page (today, the documents by or naming them);
- `summaries`, and the box's title.

This project extends those templates, and adds to what Caixa passes:

- **kinds** (each identity's kind), alongside `categories`;
- **the dashboard's numbers** (totals, years by source, identities by category and kind, Needs
  you, recent imports), computed by Caixa from the master;
- **collections**: the sidebar entries Caixa adds under Collections (Documents ▸ PDF today; each
  later source one more), generalizing `links`;
- **document entries** for person pages (date, title, link, role), generalizing `page_links`.

Without Caixa, Chattr draws its pages as today, with its own numbers on the dashboard view.

**Caixa's document pages (`caixa/documents/`)** use Chattr's base template and palette already.
They gain the box's sidebar (Chattr's sidebar as a shared template part, rendered with the same
data) and the mockup's layout.

**Data pieces (D6, D11).** The index's long lists (identity tiles, groups, mail) are written as
pieces of at most 2 MB, each `Caixa.piece({...});`, in a hidden `.data/` folder beside the index.
From disk the index loads them by script tag; served, by fetch. The first screen of each list stays
in the HTML, so the page works with scripts off. The writer and loader are Chattr's (it draws the
index); they may reuse the withdrawn `caixa/shell/data.py` and the loader in `shell.js`.

**Identities (`caixa/identities/`)**, built in tickets 02–05: kinds, found names and matching,
authors folded into identities, item roles, their service methods and CLI. `people.kind` (a
service method to set kinds) is added back from the withdrawn ticket 12.

**The window, `caixa serve`**, serves the pages as box files; served, the pages use the existing RPC
(`people.*`, `documents.*`, `identities.*`). `box.status` says whether the box is read-only, and the
pages then show no tools.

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
`name`, with the source as its service). A later import finds it and links by itself. The `tag` status stays in the schema from migration 8 but the screen no longer offers it (D19).

**Data pieces** (in the hidden `.data/` folder beside `index.html`, D11):

- **Identities:** every identity's tile: name, kind, category, subcategory, counts by source, span,
  initials, colour. About 160 bytes each, so 5,000 identities make about 0.8 MB, in pieces.
- **Group Texts:** the groups' tiles.
- **Mail:** every conversation's row (account, labels, date, subject, person, count).
- **Find:** names, aliases, titles and tags, split by first letter.

### Key flows

1. **A PDF import** (ticket 01): the documents are filed and read, then the index is redrawn alone
   (Chattr's `publish_index` with Caixa's links), so **Documents ▸ PDF** shows at once.
2. **An import or Update the pages:** the collector files its items; identities and found names are
   updated; Chattr draws the index (with its pieces) and the person pages touched; Caixa draws the
   document pages.
3. **Opening the index from disk:** the dashboard shows from the HTML; a view (All, a category,
   Group Texts, Mail) shows its first screen from the HTML, then the loader adds its pieces. With
   scripts off, the first screen and every link work.
4. **Served:** the same page, opened through `/box/`, asks `box.status`; unless read-only, its tools
   appear when there is something to act on (as today: a selection, a hovered tile). Changes wait
   for **Update the pages**, as today.
5. **An identity page:** the left bar filters the entries already in the page by year and source;
   the calendar follows; the address keeps the choice.

## Requirements

### R1. The PDFs on today's index *(done, ticket 01)*

- After a PDF import, and after document changes are drawn, the index shows **Documents ▸ PDF
  (n)**, with no message import or full redraw.

### R2. Built onto the existing pages

- Chattr's index and person pages and Caixa's document pages are extended; no page is replaced by a
  new one.
- Everything they do today keeps working, and today's tests of it (including the end-to-end tests
  `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`) keep passing
  unchanged, except where the maintainer agrees to a change.
- Caixa's additions reach Chattr through the hooks above; a new source adds its sidebar entry, its
  dashboard card and its identity links through them.

### R3. The index's long lists as data

- The identity tiles, the groups and the mail list are written as pieces of at most 2 MB in a hidden
  `.data/` folder beside `index.html`, written only when their content changes.
- From disk they load by script tag; served, by fetch, under the box's current script policy.
- Each view's first screen is in the HTML; with scripts off, it and every link work.
- Only what is on screen is drawn (about 500 tiles at most), so 5,000 identities scroll smoothly.
- The look and behaviour of the views do not change.
- A missing or damaged piece is named in the page; the rest works.

### R4. The dashboard

- The index opens on a **Dashboard** view (the sidebar's first entry), as the mockup shows:
  - four totals: items, identities, size on disk, years;
  - one timeline across the years, by source, on one scale;
  - one card per collection the box holds, every card the same size whatever it holds: its count,
    a short line, a sparkline, the identities with the most items;
  - **Identities** by category and kind (counts, never names);
  - **Needs you**: names to match and identities to sort, each a link, with its button only when
    served;
  - **Recently added**: the last five imports that added something (D13).
- Documents (PDF) are a source like the others when the box holds them (D21): a card, a colour in
  the timeline, a row in the All view's source table, and a part of the totals.
- It shows nothing the box does not hold: no card for a source not imported.

### R5. The sidebar

- On the index and on the document pages, the same sidebar:
  - **Dashboard**;
  - **Caixa:** All, with Unrecognized (and Names to match under it, when served) and Unassigned;
  - **Identities:** Family, Friends, Business, Acquaintances and their subcategories, with
    today's chevrons, colour dots, add, rename and remove;
  - **Collections** (no brackets): Group Texts (was Groups), Mail with its accounts and labels
    (today's folds), Documents ▸ PDF; each later source when imported.
- **Every entry that has entries under it shows a chevron** (open or closed): All, each category,
  Mail, Documents.
- Counts on every entry, the same everywhere.
- Served, categories and subcategories accept dropped identities, as today.
- The find box sits at its top (R11).

### R6. Identities on the index

- All, Unrecognized, Unassigned, each category and subcategory stay views of the index, as today,
  with today's tiles: a colour for each identity, initials, name, and a smaller line of items and
  years (the mockup's hierarchy: name larger than the line beneath it).
- Added, as in the mockup:
  - a filter by name, handle or alias;
  - kind chips: All kinds, People, Businesses (only kinds the box holds; D19);
  - sorting by name, most items or latest;
  - a letter rail on the right;
  - a business's face is square.
- Served, everything today's index does still works (select with ⌘-click, Shift and a box;
  move by drag or buttons; merge by drop; rename; delete; name Unrecognized handles; subcategories;
  the work bar; the pause while Caixa works). Added: **set the kind** of the selected identities,
  among the actions that appear with a selection.

### R7. Collections

- **Group Texts** and **Mail** stay views of the index, renamed and regrouped, their lists from data
  pieces (R3); Mail keeps its accounts and labels as today.
- **Documents ▸ PDF** (`Documents/PDF/PDF.html`), as the approved mockup shows (D19):
  - the box's sidebar;
  - one heat map of documents by month, in four steps from `#FFE600` (fewest) to `#FF8800`
    (most), with grey for none;
  - **authors drawn as identity tiles** (colour, initials, name, a smaller line), filtered by
    **All, Matched** (to an identity), **Unrecognized** and **Unassigned**; no "To review", no
    "By kind", no stacked or folded year sections;
  - **a window of five years** with a chevron on each side: the left chevron opens a popup of every
    earlier year, the right of every later year; choosing one selects it and moves the window; an
    **All years** button;
  - **Tags**, a button that opens a popup of the known tags, with an **Or / And** switch (Or by
    default); the chosen tags show as removable chips. A tag describes a document's content, never
    an identity waiting to be matched;
  - a filter over titles, authors and tags from disk; served, search inside the text with page
    snippets, and Ask, as today;
  - author tiles, opening the author's pages as today.

### R8. Identity pages

- Chattr's person page (`People/<Name>/<Name>.html`) keeps its entries and conversation links, and
  replaces its years bar and stacked calendars with, as the mockup shows:
  - **a left bar:** name, kind and category; **Years** (a toggle per year with its count, and
    All, the year above its count, the count smaller); **Sources** (the same toggle and highlight
    as years, with its count, and All); **How they are linked** (counts by role); **In common**
    (the identities and groups most shared); **Reset filters**;
  - **one calendar** above the entries: a week-by-week row per chosen year, or every year; a click
    on a week goes to its entries;
  - the active filters, years and sources, as chips beside Reset, each removable;
  - **once any filter is set, a content search field** that narrows the entries further. It reads
    inside the texts of messages, mail and documents (D20), so it works when served; opened from
    disk it shows disabled, with the reason (D19).
- Years and sources combine; the address remembers the choice.
- The documents by or naming the identity are entries among the others, by date, under the source
  PDF (from Caixa's document entries).
- Served: rename, merge, names and handles, kind and category, as tools beside the name.

### R9. Identities, authors and tags

- **Kinds (superseded 2026-12-02, R17):** identities no longer have a kind that is set or shown;
  Business is a category (D25).
- **Authors (superseded 2026-12-02, R17, D24):** a PDF's author is a found name, matched like any
  other; none becomes an identity automatically.
- **Matching an author** links its documents with the role `author`. The folder follows the
  identity's name, recorded as a move for undo. Renaming or merging the identity refiles its
  documents.
- **Tags in file names:** a tag matching an identity links the item with the role `named`; others
  become found names (`filename_tag`).
- **Lessons:** a decision (match or new identity) is remembered and applied at the next import. An
  identity waiting to be matched is never a tag (D19).
- **Author knowledge** (`.caixa/author-knowledge.json`) stays as it is. A match also records the
  accepted name there.

### R10. Names to match

- The service and CLI are built *(ticket 05)*.
- **The page:** a view of the index (`#names`), shown when served, reached from Needs you and from
  Unrecognized, as the approved mockup's table: **Name found** (and its items), **Where** (handle
  or PDF author; a source is listed only when names from it are waiting), **Best match** (and why),
  **Identity**: **Match** as the main button, and **one text field**. Typing a few letters lists the
  existing identities to merge into, and "Create … as a new identity"; the hint ("Or type a few
  letters of a name…") shows once, on the topmost open row, and the others stay blank (D19). A
  decided row shows the decision and **Undo**. There is no Another… button, no New identity
  button and no "Just a tag".
- Tabs by source; one count of the names waiting, the same in the sidebar, the tabs and Needs you.
- A name in a file name that is a word is matched only by name (the same name, an alias, a close
  spelling), never by who shares its documents; with no such match it stays waiting.

### R11. Find

- A find box at the top of the sidebar, on the index and the document pages.
- From disk: names, aliases, titles and tags, from a find index in pieces by first letter (only the
  pieces for the letter typed load).
- Served: also inside messages, mail and documents (D20: the message index of ticket 12, and the
  existing document search).
- Results by kind (identities, group texts, documents, tags), each a link.

### R12. Two modes

- Every page works from `file://` in Chromium and Safari, and through `caixa serve`.
- Tools appear only when served and not read-only (`caixa serve --read-only`).
- With scripts off, every link works and each list shows its first screen.

### R13. Chattr stays independent

- Chattr on its own draws its index and pages, with its own numbers on the dashboard, and its tests
  pass.
- Its conversation and mail pages are unchanged.

### R14. Existing boxes

- A box drawn by an older version is redrawn with the new templates when it is opened (as today,
  by the templates' fingerprint). Nothing is removed that Chattr or Caixa did not write.

### R15. Non-functional

- Size budget at the target scale (400,000 items, 5,000 identities): `index.html` under 300 KB; any
  data piece under 2 MB. Checked on the synthetic family's box with a list made large enough to
  need several pieces (D14).
- Performance: a view opens within a second from disk on the maintainer's Mac; 5,000 tiles scroll
  smoothly.
- No page text in logs; the data pieces hold no more than the pages show.
- Accessibility: real buttons and links, keyboard use for filters and lists, contrast as today's
  Nord palette.

### R16. The screen, and the review gates

- **The screen shows only what the box holds.** No placeholder entries or cards for sources not
  imported, no messages about technical limits, no explanatory banners where a hint already
  exists. Readiness for the future lives in the code.
- **Tools appear when there is something to act on**, as today: selection actions with a
  selection, the work bar when changes wait, served-only tools only when served.
- **Visual hierarchy follows the mockups:** names larger than their details, numbers aligned,
  colours as today's palette (each category's and each identity's colour kept).
- **UI review gate.** Every ticket that changes a screen ends at a gate:
  - screenshots of the screens it changes, in the states its gate names, from disk and served,
    light and dark, at deviceScaleFactor 2, published as a design-review artifact for the
    maintainer (D22: screenshots are never kept in the repository);
  - beside each, the matching mockup screen and the same screen before the change;
  - the ticket stops there. It is marked done only after the maintainer approves, and the approval
    (or the changes asked) is noted in the ticket.

### R17. One identity system *(round two, 2026-12-02)*

Seeing the first full import live, the maintainer found a second system: PDF "authors" on the PDF
page, with their own tiles, groups, per-year pages and a separate Business kind, beside the
identities of the index. An author is a notion from PDF metadata; for the box it is **a name found
for an identity**, the same as any other source's. Everything below follows from that (D23).

- **One list.** The index lists every identity whatever its sources (messages, mail, documents),
  with its items by source (the hover breaks them down, PDF among them). Sidebar counts, the
  All, Unassigned and category views, filter, sort and the letter rail include identities that
  have only documents. An identity with no messages has the same identity page (R8), its
  documents being its entries.
- **A name read from a PDF** (its author) is matched like any found name (D24): an exact name or
  alias of an identity links at once; anything else, including names in the owner's organized file
  names, waits as Unrecognized with the closest identity and the reason it is offered. No identity
  is created automatically, and none gets a category or kind automatically.
- **Unrecognized is for every source** (D26): a name that matches nothing is a tile there, as an
  unnamed handle is, with the same naming field (type to match an identity or to name a new one),
  the same drag to merge, and a page listing its documents. Names to match is the table of the
  same list, with suggestions, and a **Match all that have a suggestion** button (only for names
  that are the same name, or the same without a company suffix; asked first, with the count).
- **Business is a category** (D25): an identity is a business when it is in the Business category
  or one of its subcategories, and for nothing else. The Person/Business setting
  (`people.kind`) is no longer set, shown or offered: the People and Businesses chips, the "Is a
  person / business" tools and the business-by-suffix guess in Names to match go; a Business
  tile keeps its squarer face. The stored kinds stay in the database, ignored.
- **Matching gives the category, for every kind of identity, not Business alone.** Whatever is
  matched to a known identity, from any source (a PDF's author, a handle, a file-name tag), takes
  that identity's **category and subcategory** if it has them: the PDF whose author is Apple, an
  identity in Business, is in Business; the one from a family member is in Family, and in the same
  subcategory. If the identity has none yet, whatever is matched to it takes one when the identity
  is assigned, and follows it if the identity is moved. So a document has no category of its own,
  only its identity's, and every view that groups by category (the index, the PDF page) groups
  documents the same way.
- **Merging and renaming** an identity with documents refile its documents as today; a merge of
  two identities, wherever they were found, is one operation (`people.merge`).
- **Clean-up of what the first import created (D27):** a one-time, recorded step returns to
  Unrecognized each identity created automatically from a PDF author that is untouched since: no
  category or subcategory, no messages or mail, never edited or named by hand, with no name or
  alias given by the owner. It goes back with its documents and its closest match. It reports how
  many before changing anything (and as a dry run on the command line). Identities the owner sorted
  or edited stay.
- **A source is named by what it is** (D28): the All view's table, the Dashboard card and the
  chart legend say **PDF**, not "Documents"; a later format gets its own name. "Documents" stays
  only as the sidebar's group.

### R18. The PDF page as the documents view *(round two)*

R7 stands except where it spoke of authors. The page keeps its heat map, the five-year window with
chevrons, Tags with Or / And, search inside the documents and Ask. It changes so:

- **No author tiles, no author pages.** The tiles and the per-year pages
  (`Documents/PDF/<year>/<Author>/<Author>.html`) are no longer drawn; the files stay filed by year
  and author on disk. The count a tile showed and the page it led to could not match; neither
  exists now.
- **Category buttons** (All, Family, Friends, Business, Acquaintances, Unassigned, Unrecognized,
  each with its count) replace Matched / Unrecognized / Unassigned, and count the same as the
  sidebar.
- **The documents are rows** (date, title, identity with its category dot, tags), in the order of
  their dates, narrowed by the category, year, tags and the words typed. They come from data
  pieces and only the rows near the screen are drawn (R3), so 2,000 documents, and more later, are
  as light as the index's lists. A row opens the PDF in the overlay, at its page when it came
  from a search; its identity name links to the identity's page.
- **From disk** a field filters titles, identities and tags; served, search inside the text and Ask
  work as before.

## Acceptance criteria

- [x] After a PDF import, `index.html` links **Documents ▸ PDF** with its count, with no message
      import. *(Ticket 01.)*
- [x] Kinds, authors as identities, tags in file names, found names with their service and CLI.
      *(Tickets 02–05.)*
- [ ] Every test of today's pages passes unchanged, unless the maintainer agreed to a change.
- [ ] The index opens on the dashboard; every card is the same size; no card or entry for a source
      the box does not hold.
- [ ] `index.html` holds no per-identity or per-item list beyond each view's first screen, and stays
      under 300 KB on a synthetic box made large; its pieces are at most 2 MB.
- [ ] The sidebar shows Dashboard, Caixa, Identities and Collections, with today's chevrons, colours
      and drag and drop, on the index and the document pages, with the same counts.
- [ ] Identity tiles keep their colours; the filter, kind chips, sort and letter rail work; served,
      every action of today's index works, and a kind can be set.
- [ ] The PDF page has one yellow-to-orange heat map, identity-style author tiles, the group
      filters, the five-year window with its popups, the Tags popup with Or / And, and no folded
      years.
- [ ] Every identity's page has the left bar and one calendar; years and sources combine, the
      calendar follows, Reset restores all, the address keeps the choice; documents are among the
      entries.
- [ ] Names to match is the mockup's table, with one count and one text field per row; word names
      are not matched to people by shared documents.
- [ ] Find returns names, titles and tags from disk, and, served, pages inside documents.
- [ ] Every page works from `file://` and served; tools only when served and not read-only; with
      scripts off, links and first screens work.
- [ ] Chattr on its own draws its index and pages, and its tests pass.
- [ ] Every ticket that changes a screen passed its UI review gate with the maintainer.

### Round two (R17, R18)

- [ ] The index lists identities that have only documents: they are tiles in All, Unassigned and their category, counted in the sidebar, with PDF in the hover's breakdown; their page lists their documents.
- [ ] The PDF author "Apple", matching the identity Apple that is in Business, is linked at once and its documents are in Business; a document from a family member's identity is in Family, and in that identity's subcategory; matched to an identity with no category, a document has none until the identity is assigned, and then follows it; a name that matches nothing is a tile in Unrecognized with the naming field, drag to merge and a page of its documents.
- [ ] No identity is created, and none gets a category or kind, from a PDF's author by itself.
- [ ] Business is the Business category or a subcategory: no People / Businesses chips, no "Is a person / business" tools, no business guessed from a company suffix; a Business tile has a squarer face.
- [ ] Names to match has **Match all that have a suggestion**, which asks first with the count and links only exact and suffix-only matches.
- [ ] The clean-up reports its count first, returns only untouched automatic identities to Unrecognized with their documents and closest match, runs once, and leaves identities the owner sorted or edited.
- [ ] The All table, the Dashboard card and the chart legend name the source PDF.
- [ ] The PDF page has no author tiles or author pages; category buttons count as the sidebar does; its documents are rows from data pieces, drawn only near the screen; a row opens the overlay; the identity name links to its page.
- [ ] Every number a screen shows is what the page it leads to shows (an identity's count, the PDF page's).
- [ ] Today's tests pass; the tests that pin the old author model are changed only with the maintainer's agreement, listed on the ticket (D18).

## Testing requirements

- **Per ticket:** the ticket's own tests, plus the suites of the code it touches: `python -m pytest
  -q <files>` (with `PYTHONUNBUFFERED=1`), `pnpm --dir web exec vitest run <files>` when `web/`
  changes, Chattr's tests (`tools/chattr/tests`) when Chattr changes, and `python -m mypy
  --python-version 3.12 caixa` before every commit (the baseline is 8 errors; no new ones).
- **Today's tests stay:** the end-to-end tests of today's pages are run by every ticket that changes
  those pages, and pass unchanged. A test is changed or retired only with the maintainer's
  agreement, noted in the ticket.
- **Screens:** each UI ticket's gate (R16). Where useful, a Playwright test also checks what the
  gate showed (sizes, colours, what is hidden), so it stays that way.
- **Project verify command, at the end and when the maintainer asks** (about ten minutes):
  `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && pnpm --dir web test && python -m mypy
  --python-version 3.12 caixa`.
- **Scale:** tests at the full target scale are not part of this project (D14).
- **Fixtures:** the synthetic family only. No real data is ever committed.

### Round two

- `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_identities_authors.py tests/test_identities_names.py tests/test_documents_view.py tests/test_dashboard.py tests/test_service_people.py` (and the new test files of each ticket).
- `cd tools/chattr && python -m pytest -q tests` (identities with no messages; the source named PDF).
- `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-names.test.ts tests/e2e-find.test.ts tests/e2e-readonly.test.ts tests/e2e-pages.test.ts tests/e2e-approved.test.ts tests/e2e-big.test.ts`, with new checks for each screen; the whole suite before the project closes.
- A synthetic box of 2,000 documents and 300 authors, some matching identities that exist, for the PDF page's size and the clean-up; never real data.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification passed (RED, then GREEN)
- [ ] For a ticket that changes a screen: its UI review gate approved by the maintainer, noted in
      the ticket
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

Done: 1 (the PDFs on today's index), 2 (migration 8), 3 (authors as identities), 4 (tags in file
names), 5 (found names, service and CLI), and the hot fixes 22 and 23 (the Workers setting).
Withdrawn on 2026-12-01: the shell (the first version's 6–21).

From 2026-12-01, each a ticket, in order (tickets `20261201-01` to `-11` are items 6 to 16):

6. **The sidebar regrouped** on Chattr's index: Dashboard, Caixa, Identities, Collections; Group
   Texts; Documents ▸ PDF under Collections; the chevrons, colours and drag and drop kept (R5).
   *Gate.*
7. **The dashboard** as the index's first view, from Caixa's numbers (R4). *Gate.*
8. **Kinds on the index:** kinds passed to Chattr, square faces, kind chips, setting the kind
   (`people.kind`) (R6). *Gate.*
9. **The filter, sort and letter rail** on the identity views, and the tile text's hierarchy (R6).
   *Gate.*
10. **The index's long lists as data:** tiles, groups and mail from pieces, first screens in the
    HTML, drawing only what is on screen (R3). *Gate: nothing looks different.*
11. **The identity page:** the left bar, one calendar, chips, the address, documents among the
    entries, tools when served (R8). *Gate.*
12. **The PDF page:** the box's sidebar, one heat map, filter buttons, search (R7). *Gate.*
13. **Names to match, the view:** the table, one count, word tags by name only (R10). *Gate.*
14. **Find:** the find index and the box in the sidebar (R11). *Gate.*
15. **Read-only and both modes, end to end:** tools hidden when read-only; Playwright checks of
    what the gates approved, beside today's tests (R12). *Gate.*
17. **Full-text search of messages** (ticket `20261201-12`, D20): the FTS5 index and `search.text`,
    built before the identity page and Find that use it. *No screen; its gate is ticket 06's.*
16. **Documentation and the testing guide**, after the gates are approved: README, the box README,
    `docs/Documentation/Collector.md` (how a new source joins), Development.md, the completion
    report.

### Round two (from 2026-12-02), each a ticket, in order

Items 1–16 above are done and approved. Round two (17–22) is built, with its tickets 20261202-01 to 06; the maintainer approved the gates of 17 to 19, then removed the gates for 20 to 22 (2026-12-02), and they closed on their tests. New:

17. **The source named PDF** in the All table, the Dashboard card and the chart legend (D28).
    *Gate.*
18. **Names match, nothing is guessed:** the matching rule for PDF authors (D24); what is matched
    takes the identity's category and subcategory, whatever the category, and follows it when the
    identity is assigned or moved; Business as the category only, with the chips, the kind tools
    and the suffix guess removed (D25); and the one-time clean-up of the identities created
    automatically (D27). *Gate (the chips and tools
    go).*
19. **Identities with only documents, and unmatched names, on the index:** a spike on how Chattr
    draws an identity with no messages; then tiles, counts, the identity page and the Unrecognized
    tiles with their naming field and merge (R17, D23, D26). *Gate.*
20. **The PDF page as the documents view:** category buttons, document rows from data pieces, no
    author tiles or pages (R18). *Gate.*
21. **Names to match: Match all that have a suggestion** (R17). *Gate.*
22. **Documentation and the completion report's addendum,** after the gates are approved.

## Risks and assumptions

- **Chattr's index.js is about 1,000 lines of tested behaviour.** Changes go in small steps, each
  run against today's end-to-end tests.
- **Large person pages** (33,000 entries) stay as Chattr draws them; filtering works on what is in
  the page. Splitting them into per-year data is later work.
- **Safari from disk:** script-tag loading of pieces from `file://` is assumed to work as in
  Chromium; checked by the maintainer at ticket 10's gate.
- **Authors at once (D8):** about 1,600 organized-name authors became identities, mostly businesses;
  duplicates are merged in Names to match and on the index.
  (Superseded 2026-12-02: D24 and D27.)
- **An identity with no messages** is new to Chattr, whose pages and tiles are drawn from messages.
  Ticket 19 starts with a spike; if it is not small, the design is brought back to the maintainer.
- **Tests pinning the old author model** (`test_identities_authors`, `test_documents_view`, parts of
  `e2e-documents`) need rewriting; each is listed on its ticket and agreed first.
- **The clean-up changes the master database.** It reports first, runs once, is recorded in the change
  log, and takes nothing the owner touched.

## Decisions

- **D1 (2026-11-30, superseded 2026-12-01): shell and sections.** Replaced by D16.
- **D2: sidebar names.** **Caixa** (All, Unrecognized, Unassigned), **Identities** (the four
  categories), **Collections** (Group Texts, Mail, Documents ▸ PDF, later sources). "Groups"
  becomes **Group Texts**; "Conversations" is retired.
- **D3: identities, not people.** Identities have a kind (person, business, organization; places
  later). The `people` table keeps its name.
- **D4 (superseded 2026-12-01): Caixa owns the shell.** Chattr keeps drawing the index and person
  pages (D16).
- **D5: the first ticket** puts the PDFs on today's index, in this project.
- **D6: data files are scripts.** They load by script tag from disk and by fetch when served, under
  the box's current script policy. They now hold the index's long lists.
- **D7 (superseded 2026-12-01): Caixa draws every identity page.** Chattr's person page is extended
  instead (R8).
- **D8: authors.** Authors from the owner's organized file names become identities at once, as a
  business unless a person of that name exists. Model-found authors wait as found names.
- **D9: handles later.** Names to match covers authors and tags in file names now. Handles, photo
  tags and video tags join it later, through the same table.
- **D10 (revised 2026-12-01): where things are.** The identity views, Group Texts, Mail and Names to
  match are views of `index.html`, as today's categories are; Documents ▸ PDF stays
  `Documents/PDF/PDF.html`.
- **D11: a hidden `.data/` folder** beside `index.html` holds the index's pieces, out of sight in
  Finder.
- **D12 (revised 2026-12-01): categories are views** of `index.html`, as today.
- **D13 (revised 2026-12-01): Recently added** shows the last five imports that added something.
- **D14: no full-scale tests in this project.** The size budget is the design target.
- **D15 (2026-11-30, the maintainer): long jobs always use several workers**, wherever the work
  can be shared out: as many at once as the Workers setting (up to 12). Work that waits on a model,
  the network or the disk is never done one item at a time; what must stay serial (the database,
  moving files, the session log) is saved on one thread as each answer comes
  (`caixa.parallel.in_parallel`). First applied to reading and embedding documents (hot fix
  `20261130-22`).
- **D16 (2026-12-01, the maintainer): build onto what exists.** Chattr's index and person pages and
  Caixa's document pages are extended with the approved design; nothing is replaced by a new
  subsystem. Caixa's additions reach Chattr through the hooks it already uses.
- **D17 (2026-12-01, the maintainer): the screen shows only what the box holds.** Planning for
  future sources lives in the code, never as placeholders on the screen.
- **D18 (2026-12-01, the maintainer): UI review gates.** Every ticket that changes a screen stops at
  a gate with screenshots for the maintainer, and is done only when approved (R16). No test of
  today's behaviour is retired or rewritten to pass without the maintainer's agreement.

- **D22 (2026-12-01, the maintainer): screenshots are not kept in the repository.** They are
  review material, not project files, and would only grow the repository. Each gate's screenshots
  are published as an artifact (as the design mockups are) and sent to the maintainer; the
  repository holds only the ticket's note of what was approved. The screenshots first kept here
  (`tickets/screenshots/`) were removed from the branch and its history, which was rewritten.
- **D19 (2026-12-01, the maintainer): the mockup as revised and approved.** Changes to the first
  design, each already in the requirements above:
  - identities have two kinds on the screen, **person and business**; "organization" and "places"
    are not shown (the stored `organization` value, if any, displays as business; the schema is
    unchanged);
  - the sidebar's Collections has no brackets and every parent entry has a chevron;
  - nothing shows "not yet"; the sample box holds messages, group texts, mail and PDFs;
  - Documents authors are identity tiles; the filters are All, Matched, Unrecognized, Unassigned;
    **"To review" is dropped**;
  - the years filter is a window of five with chevron popups; **Tags** replaces "By kind", Or / And;
  - heat maps use four steps from `#FFE600` to `#FF8800`, grey for none;
  - an identity's years toggle shows the year above a smaller count; sources filter like years,
    chips beside Reset; a content search appears once a filter is set;
  - Names to match: **no "Just a tag"**, no Another… and no New identity button; one text field.

- **D20 (2026-12-01, the maintainer): full-text search of messages is built in this project**
  (ticket 20261201-12): an FTS5 index over message and mail text (migration 9) and a read-only
  `search.text` service method. It serves the content search on an identity's page and Find. This
  pulls forward part of the search planned for a later stage.
- **D21 (2026-12-01, the maintainer): a source the box holds is shown as a source everywhere.**
  Documents (PDF) are counted and drawn as a source on the dashboard (card, timeline colour), in the
  All view's source table and in the totals, as messaging and mail are; nothing is shown for a
  source the box does not hold.

- **D23 (2026-12-02, the maintainer): one identity system.** A PDF author is a name found for an
  identity, as any other source's; there is no second list of authors with its own interface. The
  index lists every identity, whatever its sources. (R17)
- **D24 (2026-12-02, the maintainer): found names wait, with a suggestion.** An exact name or alias
  links at once; anything else waits as Unrecognized and in Names to match with the closest identity
  and why. Nothing is created automatically. (R17)
- **D25 (2026-12-02, the maintainer): Business is a category, and a match gives its category.**
  Business means the Business category or a subcategory of it, and nothing else. This is not a rule
  for Business alone: whatever is matched to a known identity takes the category and subcategory
  that identity has, and if it has none, whatever is matched takes one when the identity is
  assigned. The Person/Business kind setting is no longer used. (R17)
- **D26 (2026-12-02, the maintainer): Unrecognized is for every source.** Unmatched PDF names are
  tiles there, like unnamed handles, with the same tools; Names to match is the table of the same
  list. (R17)
- **D27 (2026-12-02, the maintainer): the identities the first import made automatically go back**
  to Unrecognized if untouched, once, after a report of how many. (R17)
- **D28 (2026-12-02, the maintainer): a source is named by what it is.** PDF, not Documents, in the
  table, card and legend. (R17)

- **D29 (2026-12-02, the maintainer): the gates of tickets 04 to 06 of round two are removed.** They
  closed on their tests; the rewrite of the tests that pinned the author tiles and pages (25 tests,
  listed on ticket 20261202-04, and the author-page check in `e2e-pages`) was agreed. Correct moved
  from the author cards to the row, and the category buttons count documents.

- **D30a (2026-12-04, the maintainer): organized PDFs are the owner's word.** For files organized with an author
  and tags, the name alone assigns the date, the identity and the tags. The import's organized checkbox imports
  only PDFs that start with a date in brackets, `(YYYY)` or `(YYYY-MM-DD)`, and have an author in brackets after
  it; uses no OCR and no model; clears the tags a model made before it imports and makes only the tags of the
  names; and deletes each original from its folder once its copy in the box is checked. Such an import cannot
  be undone. **Remove the PDFs** (Settings, `caixa documents clear`) takes every PDF, its records and every tag
  out of the box. Built 2026-12-04 as `organized_only`; the older `organized` option (D30, with models) stays for
  the dry run.

## Open questions

None at the time of writing round two. The tests that pin the old author model are listed on their tickets and agreed with the maintainer before they change.

Questions that come up while building are brought to the maintainer, and their answers
recorded under Decisions.
