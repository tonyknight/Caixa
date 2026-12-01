---
release_train: Istanbul
project: InterfaceUpdates
tags:
- Release Train
- Project
hierarchy:
- Istanbul
- InterfaceUpdates
last_reviewed: 2026-12-01
focus: "The approved design applied onto the box's existing pages (Chattr's index and person pages, Caixa's document pages): a dashboard of fixed-size cards, the sidebar regrouped, identities with kinds, identity pages with their filters in a left bar and one calendar, Names to match, find, and an index that stays small, from disk and with Caixa running"
worktree: false
origin_branch: working
execute_branch: 2026-Istanbul/InterfaceUpdates
---

# Project

## Background

Phase 1 (`Istanbul/Phase1-Collector`, v0.5.0) built the box, its master database, Caixa's window
and the message collectors. Phase 1.5 - Mbox (v0.5.1) added mail. Phase 1.5 - PDF (merged into
`working` on 2026-11-30) added documents, starting with PDF. Each project added a source, and each
added it to pages that were designed for the first one: messages.

The maintainer's real box shows where that stops working:

- **The index does not scale.** `index.html` is 17 MB and growing. It writes every person tile,
  every group and every mail conversation into one file, so each mbox makes it larger, and the
  mail card on the dashboard grows out of proportion to the other cards.
- **One collector owns the front page.** Chattr, the message converter, draws the box's index.
  Other sources can only add a link to its sidebar. After a PDF import the index shows nothing
  new: the **Documents ▸ PDF** link appears only when the messages pages are next redrawn, and
  `Documents/PDF/PDF.html` feels like a separate site, without the management the other data has.
- **People are not all people.** The index's "people" include businesses and organizations. A
  PDF's author is an *author*, linked to a box person only when the names match. A wrong author
  cannot be matched to an existing identity, or made into a new one.
- **Identity pages put their tools in the header.** The years list and the calendars stack up at
  the top of a person's page, taking more room with every year. There is no way to filter by
  source, or by several years and sources at once.
- **The gap between from-disk and served pages will grow.** Until now, Caixa running meant
  importing and authoring, and from disk meant static pages with links. Search, Ask and later
  features need the database at run time, so the difference has to be designed, not left to each
  page.

Caixa will soon import photos, home videos, audio and Obsidian vaults. Each brings its own metadata,
and much of it names people, businesses, organizations or places: a photo's tags, a video's file
name, a note's links. This project sets the pattern every new source follows: it lands in the box
the same way, and everything that can be linked to an identity is.

The design was worked out with the maintainer on 2026-11-30, with mockups (*Caixa box pages at
scale: mockups*, a private canvas: https://claude.ai/artifact/AkN2rAiLkv9L4RTSa2iug4). They are
described in *The design session* below, so this file stands without them.

## Goals

- **A dashboard that conveys the box.** The index opens on a dashboard of fixed-size cards. Its
  size stays small, about 150 KB, whatever the box holds: its long lists load as data.
- **Built onto what exists.** Chattr's index and person pages, and Caixa's document pages, are
  extended with the approved design. Nothing that works today (the categories, their chevrons and
  colours, selection, drag and drop, naming handles, the work bar) is rebuilt or lost.
- **One set of pages, two modes.**
  - **From disk**, an heir can browse, filter, and find any name, title or tag.
  - **With Caixa running**, the same pages turn on authoring, search inside the text, Ask, and
    live counts.
- **Room for new sources, in the code.** A new source adds its entry to the sidebar, its card to
  the dashboard and its links to identities through the hooks Caixa already gives Chattr. The
  screen shows only what the box holds.
- **Identities.** People, businesses and organizations (places later), each with a kind. Every
  source links its items to identities, by role.
- **Names found are matched.** Every name an import finds waits until it is matched to an
  existing identity, made into a new identity, or kept as a plain tag:
  - a message handle;
  - a document's author;
  - a photo's tag;
  - a tag in a file name.

  A match is remembered as one of the identity's names, so later imports link by themselves.
- **Identity pages with a left filter bar.**
  - Toggle buttons for years and sources, in any combination.
  - One calendar at the top that follows the filters.
  - How the identity is linked, and who they share items with.
  - A reset button.
- **The PDFs straight away.** A PDF import puts **Documents ▸ PDF** on the index at once (the
  first ticket), so the maintainer can test the PDF import with identities assigned.

## Non-goals

- Importing photos, video, audio or Obsidian vaults. This project prepares their place; each is a
  project of its own.
- Places as an identity kind. The model leaves room for them; they come with photos.
- Search across mail and messages, the personal model and Ask beyond documents (Stage 2).
- Presentation mode, read-only on its own port (Stage 3). The served pages are built so it can
  reuse them.
- Rewriting how messages, mail or documents are imported.
- A release. Phase 1.5 - PDF is released once the maintainer has tested it with identities.

## Target users

- **The owner**, with Caixa running: imports, sorts identities, matches names, corrects authors,
  and searches. They know their box, and need tools that stay quick with thousands of identities
  and hundreds of thousands of items.
- **An heir**, opening the box from disk, perhaps years later, with no Caixa and maybe no
  JavaScript. They need to see what is in the box, find a person or a document, and open
  anything. Every link must work.

## User stories

- As an owner, I want the dashboard to show everything in my box at a glance, the same size
  however much I import.
- As an owner, I want my PDFs on the index straight after I import them.
- As an owner, I want to match a PDF's author to someone already in my box, or make them a new
  identity, so every document from them is in one place.
- As an owner, I want a photo with three people tagged linked to each of the three.
- As an owner, I want a video named `(2019-12-06) School play [Ana Costa] [João Costa].mp4` linked
  to Ana and João.
- As an owner, I want businesses and organizations kept apart from people, as their own kind of
  identity.
- As an owner, I want to filter someone's page to 2019 and 2020, iMessage and PDF, see the
  calendar follow, and reset with one click.
- As an heir, I want to open the box from disk and find a person, a document or a mail thread,
  without installing anything.

## Constraints

- **Scale:** 50 GB or more, up to 400,000 items, up to 5,000 identities.
- **From disk:**
  - every page works from `file://`;
  - browsers refuse `fetch` of local files, so data files are scripts loaded by a script tag;
  - with scripts off, every link still works and the first page of each list is in the HTML.
- **Served:** box pages are served under a Content-Security-Policy that admits only the pages' own
  scripts, by hash. Data files need a policy that admits them, and nothing else.
- **Independence:** Chattr runs without Caixa. The box's files work without Caixa.
- **Durable formats:** HTML, JSON, SQLite; nothing proprietary.
- **Privacy and data:**
  - no page text in logs;
  - tests use the synthetic family only;
  - the maintainer's real data is never committed.
- **Workflow:**
  - commits are authored by the maintainer, with a `Co-Authored-By` trailer;
  - targeted tests per change; the full suite only when the maintainer asks.

## Success criteria

- `index.html` stays under 300 KB in a box at the target scale; any page under 1 MB; any data file
  under 2 MB.
- A PDF import shows **Documents ▸ PDF** on the index without a messages redraw.
- Every PDF author is an identity, or a name waiting to be matched.
- An identity page filters by years and sources together, and resets.
- The same pages work from disk (in Chromium and Safari) and with Caixa running.
- The maintainer imports their 2,000 PDFs, assigns identities to the authors, and is ready to
  release Phase 1.5 - PDF.

## What went wrong (2026-11-30 to 12-01), and what changes

Tickets 01–05 (PDFs on the index, migration 8, authors and tags as identities, found names and
their CLI) and the hot fixes 22–23 (every long job uses the Workers setting) went as planned, and
the maintainer imported 2,100 PDFs with them.

Tickets 06–21 did not. The Requirements, written by the assistant, turned the design session's
"shell and sections" into a new subsystem (`caixa/shell/`) that **replaced** Chattr's index and
person pages instead of extending them (R13, D4, D7 said so; the consequence was never put to the
maintainer plainly). It was built in one unsupervised run, ticket after ticket, and the result was
neither the old interface (A) nor the approved mockups (B), but a third thing (C):

- **What A had was lost:** the folding sidebar with its chevrons, each category's colour, a colour
  for each person, the tools that appear only when something is selected, naming handles by drag
  and drop and suggestions.
- **What B showed was not built:** the PDF page kept its stacked, folded years instead of filter
  buttons and one heat map; Names to match became rows of repeated buttons instead of the
  mockup's table; tile text lost its hierarchy.
- **Instructions were taken too literally, and became noise on the screen:** "plan for future
  sources" became "not yet" entries and dashed cards for what the box does not hold; a note about
  overflowing boxes became text on the page.
- **Nothing was looked at.** The tests checked that buttons existed and called the right methods;
  no screen was ever compared with its mockup. When the old index's end-to-end tests failed, they
  were retired without asking, which hid the loss of A's behaviour.
- **A completion report was written** for work nobody had seen.

On 2026-12-01 the maintainer withdrew tickets 06–21: the code went back to `231478b` (after hot fix
23), keeping two backend fixes found on the way (names given in order when documents are read in
parallel; a found name added once when two drawings run at once). The withdrawn commits stay in the
history; self-contained parts of them are reused where they serve the plan (the data-piece writer
and loader, the dashboard's numbers, `people.kind`, an identity's facts, the find index).

**What changes:**

- **Build onto Chattr's output.** There is no shell. Chattr keeps drawing the box's index and person
  pages; Caixa extends them through the hooks it already uses (sidebar links, person-page links,
  categories), and Chattr's own look is the starting point for every new page.
- **The screen shows only what the box holds.** Readiness for future sources lives in the code. No
  placeholder entries, no messages about limits, no permanent toolbars: tools appear when there is
  something to act on, as in A.
- **A UI review gate in every ticket that changes a screen.** The ticket stops at its gate with
  screenshots (the mockup, the page before, the page now; from disk and served; light and dark),
  published as an artifact (never kept in the repository), for the maintainer. It is marked done only after the maintainer approves, and the approval is noted
  in the ticket.
- **No test is retired or rewritten to pass without the maintainer's agreement.** A failing test of
  existing behaviour means the change broke something.
- **Reports follow approval.** Documentation and the completion report are written after the
  screens are approved.
- **Smaller runs.** Implementation (the maintainer's choice: Sonnet) works one ticket at a time up
  to its gate.

## The design session (2026-11-30)

*(As agreed then. "Shell and sections" below is superseded: see* What went wrong *above. The
sidebar, the mockups and the identity model stand.)*

Agreed with the maintainer:

- **Approach: shell and sections.** Of three approaches, this mix of the other two was chosen:
  - **a one-page app over data files:** fast, but nothing works without scripts;
  - **pages all the way down:** the most durable, but no search across the box from disk, and
    thousands of pages to keep current.
- **The sidebar:**
  - **Caixa:** All (every identity), with Unrecognized and Unassigned as its children.
  - **Identities:** Family, Friends, Business and Acquaintances, with their subcategories.
  - **Collections:** Group Texts (was Groups), Mail with its accounts, Documents ▸ PDF, and later
    Photos, Video, Audio and Notes. This replaces "Conversations", which no longer fit.
- **Identities, not people**, wherever the box means anyone: a person, a business, an
  organization.
- **The first ticket** puts the PDFs on the index after an import, in this project rather than as
  a last hot fix on Phase 1.5 - PDF.
- **Collections shows only what the box holds.** Photos, Video, Audio and Notes appear when they are
  imported (corrected 2026-12-01; the mockups showed them dashed).

The mockups, each with a switch between **Static** (from disk) and **Served** (Caixa running):

1. **Dashboard (`index.html`):**
   - the sidebar above;
   - a find box: names, titles and tags from disk, the words inside every item when served;
   - four totals: items, identities, size on disk, years;
   - one timeline across the years, by source;
   - one card per source, all the same size: count, a short line, a sparkline, the identities with
     the most items. Sources not yet imported are dashed;
   - **Identities** by category and kind;
   - **Needs you**: names to match, identities to sort, documents to review, authors to confirm,
     with buttons when served;
   - **Recently added**.
2. **Identities:**
   - all 5,000, with a filter box;
   - kind chips (people, businesses, organizations, places later) and sorting;
   - a letter rail; tiles drawn as they scroll.
   - When served: select, move to a category, merge, rename, set the kind.
3. **A section, Documents ▸ PDF:**
   - inside the same shell, with a breadcrumb;
   - a heat map by month;
   - by year, author or kind, with Unrecognized and To review;
   - author tiles.
   - From disk, a filter over titles, authors and tags. When served, search inside the text with
     page snippets, Ask, and author tools (rename, "is an identity").
4. **How the pages are built:**
   - three layers: on disk always, in the browser without Caixa, with Caixa running;
   - the section contract;
   - the size budget.
5. **An identity's page:**
   - **The left bar:**
     - name, kind and category;
     - year toggles and source toggles with counts, each with **All**;
     - how the identity is linked (wrote or sent, received, author of documents, tagged in photos,
       named in file names);
     - who they share items with;
     - **Reset filters**.
   - **The main area:** active filters as chips, one week-by-week calendar row per chosen year,
     and the entries of every source by day.
6. **Matching found names to identities** (served only):
   - every found name, with where it came from and how many items, and the best match with why;
   - **Match**, **Another…**, **New identity**, **Just a tag**, with undo;
   - tabs for handles, PDF authors, photo tags and file-name tags;
   - one photo with three tags, each linked to its own identity.

Proposed for the Requirements, from the session:

- **Identities have a kind:** person, business or organization.
- **Document authors fold into identities.** An author's name becomes one of an identity's names,
  so fixing an author means matching or renaming one identity.
- **Found names are held until matched,** with where each came from.
- **New roles:** the item-to-identity links (`sender`, `recipient`, `participant`, `depicted`,
  `mentioned`) gain `author`, and one for a name in a file name.
