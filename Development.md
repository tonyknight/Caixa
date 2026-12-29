# Development

A rolling record of how Caixa is being built: the idea, the way we work, each project from first
plan to completion, what went wrong along the way and what we learned, and what is waiting. It is
updated at the end of every project. The detail of each project (briefing, Requirements, tickets
and completion report) lives under [`docs/ai/`](docs/ai/); this file is the story that ties them
together.

- [The idea](#the-idea)
- [How we work](#how-we-work)
- [Timeline](#timeline)
- [Phase 1: Collectors](#phase-1-collectors-2026-11-01-to-2026-11-19)
- [Phase 1.5: Mail without the noise](#phase-15-mail-without-the-noise-2026-11-19-to-2026-11-24)
- [Phase 1.5 - PDF: Documents](#phase-15---pdf-documents-2026-11-24-to-2026-11-30)
- [Social: Facebook and Instagram posts](#social-facebook-and-instagram-posts-2026-12-10)
- [PerfPhaseA: Python, SQLite, rendering and UI performance](#perfphasea-python-sqlite-rendering-and-ui-performance-2026-12-10)
- [qfoto: photos](#qfoto-photos-2026-12-24)
- [Phase1-QfotoIntegration: photos in the box](#phase1-qfotointegration-photos-in-the-box-2026-12-25)
- [Phase1QAudio: music and spoken word](#phase1qaudio-music-and-spoken-word-2026-12-25)
- [Phase1-QaudioIntegration: audio in the box](#phase1-qaudiointegration-audio-in-the-box-2026-12-27)
- [Issues we ran into, and what they taught us](#issues-we-ran-into-and-what-they-taught-us)
- [Where things stand](#where-things-stand)
- [Backlog](#backlog)
- [Next](#next)

---

## The idea

A generation ago a life survived as photo albums, letters, tapes and paper. Today it is born
digital, spread over phones, cloud accounts and messaging apps, and it can vanish with a lost
device, a closed account or a death nobody planned for. Even people who export their data carefully
are left with a pile organized for each platform's database, not for a person: opaque file names,
dates in sidecar files, UTC epochs, double-encoded text, one enormous file per thread.

**Caixa** (Portuguese for *box*) is an open-source digital-legacy system that turns that pile into
one durable box a family can use. From the first briefing it has had three parts:

1. **Collectors** turn platform exports into an archival form: plain folders, pages readable in any
   browser, people first and dates second, nothing proprietary.
2. **A personal model**: a small, open, local model that becomes the expert on the person, answering
   from the archive and citing it.
3. **A harness** that runs the box locally in a browser, so an heir can read, browse and ask.

The promises that shape every decision:

- **Local first.** No personal data leaves the computer unless the owner chooses a service.
- **Durable, open formats.** SQLite, HTML, JSON, standard image metadata.
- **Caixa is an enabler, not a requirement.** The box's files work without Caixa; Chattr (the
  message converter) runs without Caixa.
- **Import again safely.** Stable IDs: a newer export that overlaps an older one adds only what is new.
- **Everything the window does is also a `caixa` command.**

The work is staged: **Stage 1** collectors (messages), **Stage 1.5** quieter mail and further
sources (mail, PDFs, photos, home videos, Obsidian vaults), **Stage 2** the personal model,
**Stage 3** the harness and a read-only presentation mode.

## How we work

- **Bora.** Each project is a folder under `docs/ai/<Release train>/<Project>/` with a briefing,
  Requirements (agreed with the maintainer before any ticket), tickets created from the Requirements'
  Tasks Breakdown, an auto-generated `Status.md` and a completion report. Every ticket carries its
  own implementation plan, is built test-first (red, then green), verified, reviewed and closed with
  a completion note. Commit messages follow `{ticket-id} {task-id}: {title}`.
- **Release trains and branches.** The first train is **Istanbul**. Each project has a branch
  (`2026-Istanbul/Phase1-Collector`, `2026-Istanbul/Phase1.5-Mbox`) that merges into `working`, the
  integration branch, and from there into `main`, which is production only.
- **Hot fixes.** After each planned board, the maintainer tests on real exports. What that turns up
  becomes tickets in the same project ("hot fixes"), each with a plan, tests and a completion note.
  In both projects so far the hot fixes outnumbered or matched the planned tickets: real data is
  where the design is finished.
- **Synthetic data only.** Tests and fixtures use a synthetic family (Maria Costa, the owner; Ana,
  João, Rui, Beatriz…) and synthetic exports in every format. No real personal data is ever
  committed; real exports stay on the maintainer's machine.
- **Authorship.** Commits are authored by the maintainer, with AI assistance credited in a
  `Co-Authored-By:` trailer.
- **Naming.** Release trains, projects, branches, top-level folders and files meant for people are
  named by the maintainer, never invented.

## Timeline

| Date | What happened |
| --- | --- |
| 2026-11-01 | Phase 1 (Collectors) briefing and Requirements: Caixa's data architecture, Chattr carried in as the message converter. |
| 2026-11-02 | The repository's history begins (Phase 1 already well under way): the people, browse and settings pages; GPL-3.0-or-later for Caixa and Chattr; documentation of the collectors. |
| 2026-11-06 → 11-07 | `caixa serve` installs its harness from a lockfile; voicemail from named audio files; Caixa remembers where you were. |
| 2026-11-12 → 11-14 | First wave of hot fixes from real exports: Messenger speed, iMessage brought up to `imessage-exporter` 5.0.1, dated JPEGs, attachments stored once, undo and run-again, translation, speech-to-text in one run. |
| 2026-11-16 → 11-18 | One page per person; reset; the index page with categories and a dashboard (Nord theme); the owner's preference file; Caixa's own service replaces DeepSeek Harness. |
| 2026-11-19 | Phase 1 complete: 66 tickets, **release 0.5.0** merged to `working` and `main`. Phase 1.5 (Mail) scaffolded. |
| 2026-11-20 | Phase 1.5 Requirements approved; the mail workflow built (index, cleaning, sorting, import, Reduce). |
| 2026-11-21 | Conversation pages, the person-page entry and overlay, local summaries, Attachments folders. First real mbox: hot fixes 16–21, Apple Intelligence. |
| 2026-11-22 | Hot fixes from daily use: redraws on new templates, selection and nested categories, the AI benchmark, Apple Intelligence first, merge by drag, mail by account and folder, undecodable characters. |
| 2026-11-23 | Deleted people's mail, the calendar at the top, merging anywhere, an attachment race, the work bar, and the redraw made fast and batched. |
| 2026-11-24 | Phase 1.5 complete: 46 tickets, **release 0.5.1** merged to `working` and `main`. Next: PDF support. |
| 2026-11-24 | Phase 1.5 - PDF planned and built: 23 tickets on `2026-Istanbul/Phase1.5-PDF`, tested on synthetic PDFs; waiting for the maintainer's Mac. |
| 2026-11-25 | First real PDF imports on the Mac (about 150 PDFs): four hot fixes, among them the missing PDF card, numpy, errors that no longer end an import, and the session log. |
| 2026-11-27 | `caixa documents prepare` to compare Apple Intelligence with a local model on real PDFs (Gemma so far), and author knowledge learned from corrections. |
| 2026-11-28 | `prepare --organized`: owners' well-named PDFs keep their names, only a wrong date is replaced, and their authors and tags become the first whitelist. |
| 2026-11-28 | `prepare` folded into the import (D31, five tickets); `prepare` becomes its dry run, writing a preview at the box's root. |
| 2026-11-29 → 11-30 | The first full import (about 2,100 well-named PDFs): four hot fixes (authors and tags read wherever a name holds them, identical files, the source's metadata kept, OCRmyPDF's messages kept). |
| 2026-11-30 | Phase 1.5 - PDF complete: 39 tickets, merged to `working`. A design session for the box's pages at scale and identities opens `Istanbul/InterfaceUpdates`. |
| 2026-12-01 | InterfaceUpdates restarted: tickets 06–21 of the first attempt withdrawn (they replaced Chattr's pages instead of extending them); D16–D22; the maintainer revises the mockups; a new board of 12 tickets, each stopping at a screenshot gate. |
| 2026-12-01 → 12-02 | InterfaceUpdates built and approved ticket by ticket: sidebar, dashboard, kinds, filter and sort, identity page, PDF page, index at scale, Names to match, find, read-only; full-text search of messages. |
| 2026-12-02 | Round two, from the maintainer's live use of the box with the real 2,100 PDFs: one identity system (a PDF author is a name found for an identity, not a second kind of thing), Business only as a category, the PDF page as a list of documents. Six more tickets (17 to 22 of the project). |
| 2026-12-10 | A hot fix on `working` readies the left bar (Identities, Categories, Collections, all folding; a Social group). Then `Istanbul/Social`: Facebook and Instagram posts as a domain of the box, planned with the maintainer and built in a day, 15 tickets on `2026-Istanbul/Social`, tested on synthetic exports; waiting for the maintainer's real exports. |
| 2026-12-10 → 12-11 | `Istanbul/PerfPhaseA`: 11 tickets on `2026-Istanbul/PerfPhaseA` (branched from `working`) eliminating Python, SQLite, rendering, attachment filing, parser, PDF/OCR, AI, HTTP server, and UI bottlenecks while keeping HTML templates (`LAYOUT = 2`) and Chattr standalone. Synthetic benchmark shows `16.30x` faster document linking, `4.57x` faster 3-page incremental rebuild, `6.93x` faster `list_names`, and zero regressions across all stages. |
| 2026-12-24 | `Istanbul/Phase1.5/qfoto`: photos get a tool of their own, planned with the maintainer and built in a day, 29 tickets on `2026-Istanbul/Phase1.5-qfoto`, tested on made-up photos, 200,000 of them for speed; then used by the maintainer on a Mac with a real library, and closed on 2026-12-25. |
| 2026-12-25 | `Istanbul/Phase1-QfotoIntegration`: qfoto's photos become part of a box, and the people in them its identities. 14 tickets on `2026-Istanbul/Phase1-QfotoIntegration` (branched from qfoto's), tested on made-up photos, 50,000 of them for speed; to be tried by the maintainer on the real library of 54,000. |
| 2026-12-25 | `Istanbul/Phase1QAudio`: music and spoken word get a tool of their own, qaudio, as photos have qfoto. 22 tickets on `2026-Istanbul/Phase1QAudio` (branched from `working`), tested on made-up sounds, 100,000 of them for speed; to be tried by the maintainer on a real library. Its place in a box is a project of its own, later. |
| 2026-12-27 | `Istanbul/Phase1-QaudioIntegration`: vaults of music and spoken word become part of a box. 13 tickets, planned with the maintainer and built in a day, tested on made-up sounds, 100,000 of them in five vaults for speed; to be tried by the maintainer on a real vault of 700 artists. |
| 2026-12-29 | `Istanbul/QVideo`: music videos and home videos get a tool of their own, qvideo, and a place in the box, in one project. 34 tickets on `2026-Istanbul/QVideo` (branched from `working`), planned with the maintainer, tested on made-up videos, 100,000 of them in two vaults for speed; to be tried by the maintainer on real videos. |

---

## Phase 1: Collectors (2026-11-01 to 2026-11-19)

Project files: [`docs/ai/Istanbul/Phase1-Collector/`](docs/ai/Istanbul/Phase1-Collector/).

### What we set out to do

Define Caixa's data architecture (the box layout, the dates-and-people rules, a master database as
the source of truth, stable IDs) and build the first and most valuable collector: messages.
**Chattr**, an existing open tool that began as a WhatsApp-to-HTML script, was carried into Caixa
as the message converter, finished (unified schema, SQLite store) and kept usable on its own, with
changes flowing back to its own repository through a mirror.

### What was built

66 tickets: 27 from the Tasks Breakdown and 39 hot fixes from the maintainer's testing.

- **Six collectors**, each with a "how to export" card: iMessage (`chat.db`, read only, any recent
  macOS schema), WhatsApp, Messenger and Instagram, mail (`.mbox`), Google Voice and iPhone
  voicemail. Every import can be previewed, undone and run again.
- **The box**: a plain folder, complete when copied. One page per person with every source
  together, group pages, mail pages and an index of people as tiles in categories (Family, Friends,
  Business, Acquaintances, Unrecognized, Unassigned), with a dashboard and authoring tools.
- **Files**: attachments filed beside their person, named by date and sender, stored once;
  pictures as dated JPEG, audio as `.m4a`.
- **People**: Contacts (the Mac's or a vCard), Facebook friends, one person across addresses and
  services, renames and merges, the owner's decisions kept in `.caixa/owner.json` across resets.
- **Rules against noise**: message requests and non-friends left out, group conversations only
  where the owner wrote.
- **Local speech-to-text** and **translation** through any OpenAI-compatible endpoint.
- **Caixa's own window**: `caixa serve` runs the service and a small web server in one process,
  with the React window built into the package.
- **Command line** for everything, `caixa doctor` and `caixa reset`.

### Decisions

- GPL-3.0-or-later for Chattr and Caixa; Chattr's command is `chattr-cli` (2026-11-02).
- The collector left DeepSeek Harness for a service of its own, in Python; the plugin was removed
  and `harness/` renamed `web/` (2026-11-17).
- No automatic pruning: the owner removes people by hand, remembered in `owner.json` (2026-11-17).

### Issues along the way

- **The harness we started on.** Caixa first ran inside DeepSeek Harness. Its first-run dialogs,
  patches and process model kept getting in the way of tests and of the people using it, so the
  collector moved to its own Python service and window (tickets `20261117-04` and `-05`).
- **Chattr's v2 scaffolding** was more design than wiring: six wrong configuration keys, a crash on
  `sqlite3.Row` in the HTML output, and non-deterministic mbox fixtures (random MIME boundaries,
  current-time `From ` lines) were found and fixed while stabilizing it.
- **Real exports differ from documentation.** Messenger slowed down with every thread; iMessage's
  database changed columns across macOS versions (read by the columns it has, `20261112-09`);
  messages without a chat, owner replies in deleted chats and Google Voice texts duplicated as
  iMessage each needed their own rule.
- **Templates and dicts.** Twice a Jinja template read `items` on a dict as the dict's method, once
  on the dashboard and once on the Unrecognized sort; caught by tests.
- **Browser tests and redraws.** Several end-to-end tests raced with the redraw a change started;
  the tests learned to wait for it.

---

## Phase 1.5: Mail without the noise (2026-11-19 to 2026-11-24)

Project files: [`docs/ai/Istanbul/Phase 1.5 - Mbox/`](docs/ai/Istanbul/Phase%201.5%20-%20Mbox/),
including the [completion report](docs/ai/Istanbul/Phase%201.5%20-%20Mbox/(2026-11-24)%20Phase%201.5%20-%20Mbox%20Completion.md).

### What we set out to do

Phase 1 could import an mbox, but a real mailbox is mostly noise. The goal: read an mbox of any
size into an index without importing anything; clean it of junk without losing receipts or anyone
who matters; sort its senders in a window that works like the people page; import only the chosen
conversations; summarize each conversation on this computer; keep what was left out in a smaller,
Reduced mbox.

### The plan (tickets 01–15, built 2026-11-20 and 21)

- **Synthetic noisy mail**: a Gmail-shaped mbox and a second account with every case the rules
  name, plus a generator for multi-gigabyte scale tests.
- **The mail index** (`caixa/mail/index.py`): an mbox, a zip of mboxes or a folder read once into
  `.caixa/mail/index.sqlite`, split into ranges read by up to 12 worker processes (2 GB: 36.7 s
  with one worker, 9.9 s with four).
- **Cleaning** with a receipts guard and protections for people the owner wrote to, written as a
  Cleaned mbox beside the source (the export itself is never changed).
- **Sorting**: Known people chosen to begin with, everyone else to choose or ignore, with what each
  choice brings (threads, mails, size).
- **Import** of the chosen conversations, keyed by Message-ID so nothing is duplicated, recorded in
  the master (`mail`, `mail_threads`, accounts).
- **Conversation pages**: one page of cards per conversation, filed with its person, the mail's own
  HTML made safe (chosen by the maintainer after a trial on five real mails), an entry on every
  person's page and an overlay to read it in place.
- **Local summaries** of 30–50 words, in the conversation's language, marked as written by a model.
- **Reduce**: what was not imported, written to a Reduced mbox to sort again later.
- **Attachments folders** for every source, with existing boxes moved once on opening.

### Hot fixes (tickets 16–46, 2026-11-21 to 23)

The maintainer imported real mailboxes and used the people page every day. In order:

- **First real mbox (16–21):** Select all, a meter from the first click, Translate and Summarize
  switches per import, subcategories, and **Apple Intelligence** as a provider through a Swift
  helper (`tools/apple-intelligence/`), built on the maintainer's Mac with Xcode's Swift.
- **Daily use (22-01 to 22-13):** pages drawn by an older Caixa redrawn on opening and always loaded
  fresh; selecting within a category (⌘-click, Shift-⌘-click, a box); nested and flattened category
  views; an **AI benchmark** (`caixa benchmark`) that showed Apple Intelligence clearly ahead, so it
  became the first choice wherever available; cleaning made optional; a report when an import ends;
  dragging anyone onto any category; merging by dropping one person on another; mail by account,
  label and folder on the people page; quiet logs when the browser drops a connection; mail with
  characters its encoding cannot explain.
- **Larger mailboxes and a larger box (23-01 to 23-11):** deleted people no longer come back through
  their mail, which is kept under `People/Removed/`; the calendar moved to the top of person pages;
  merging works anywhere, named or not, several at once; an attachment race in parallel imports;
  received and sent mboxes of one account join; a work bar; and the redraw made fast (below).

### The redraw, from 12.8 s to about 2 s

With 48,000 pages in the maintainer's box, sorting one person had become painfully slow, because
every change redrew the whole box. Measured on a synthetic box of 3,000 mails with a picture each:

| Step | Redraw |
| --- | --- |
| Before | 12.8 s (filing 3.4 s, pages 9.2 s) |
| Data islands escaped in one pass; folders resolved once (`20261123-07`) | 7.4 s |
| Pages shared among the box's workers (`-08`) | 4.7 s with four workers |
| Only pages whose data or templates changed are written (`-09`) | 2.2 s when little changed |
| Changes batched behind **Update the pages**; sorting alone writes the people page only (`-11`) | one pass for many changes |

The terminal now ends each step of a redraw with what it did, the workers it used and how long it
took (`-10`), and the Workers setting is visible in Settings.

### Decisions (recorded in the Requirements)

- 2026-11-20: the categorized list with counts and sizes in both mail windows; Attachments folders
  for every source in this project; name-only matches not chosen until confirmed.
- 2026-11-21: mail bodies drawn as the mail's own HTML, made safe; the Apple helper built by Caixa on
  first use; subcategories two levels deep.
- 2026-11-22: Apple Intelligence first wherever it is available (Automatic, the default).
- 2026-11-23: removing someone ends them as a person, not their mail; merging by dropping anywhere,
  the one dropped on keeping their name; the work bar; changes wait for **Update the pages**.

---

## Phase 1.5 - PDF: Documents (2026-11-24 to 2026-11-30)

Project files: [`docs/ai/Istanbul/Phase 1.5 - PDF/`](docs/ai/Istanbul/Phase%201.5%20-%20PDF/),
with its completion report and testing guide.

### What we set out to do

Documents as a domain of the box, PDF first:

- import PDFs without touching the originals;
- give every archived copy a validated, searchable text layer;
- name and file each one by date and author, from evidence that a local model and the file name
  agree on;
- find documents again through search and card pages that open the PDF over the page.

The maintainer's draft had seven phases; phases 1–6 are this project, and the seventh (financial
transactions) went to the backlog.

### What was built (tickets 01–23)

- **The collector** `pdf` (`caixa/collectors/pdfImport.py`, named so other formats get their own).
  It takes a file, a folder or a zip, with preview, undo and run-again.
- **Inspection, OCR and validation:**
  - each page is classed (text, scan, old OCR layer, broken text);
  - OCRmyPDF is run on the scanned pages only;
  - broken-text pages are read by OCR from a render and left as they are;
  - the copy is checked by PyMuPDF and pikepdf, page by page, against renders of the original. A
    copy that fails is filed unchanged and can be retried.
- **Names and folders:** `(date) Title - Author.pdf` under `Documents/PDF/<year>/<author>/`, or
  `Unrecognized/`. The convention is set out in `docs/Archival names.md`, with `caixa/naming.py`.
- **Reading by a local model**, through the summaries' provider (Apple Intelligence first), never
  a remote one:
  - JSON schemas for classification and for eight types;
  - every quote verified against its page;
  - reconciliation and confidence decided by Caixa's rules, not the model's score;
  - summaries and tags from an extensible starter set;
  - a documents task in `caixa benchmark`.
- **Pages:** one per year and author, with cards and an overlay holding the browser's own PDF
  viewer, and `Documents/PDF/PDF.html` with a heat map, years, authors, Unrecognized and To review.
  The index links to it through a generic Chattr slot.
- **In the window:**
  - search by words, the first full-text index in Caixa (FTS5, accents aside), and by meaning
    (passages, an endpoint's embeddings, reciprocal rank fusion);
  - Ask, with checked citations;
  - corrections and tags, batched behind **Update the pages**.
- **People:** authors and people named are linked in `item_people`, and documents are listed on
  person pages through a second generic Chattr slot.

### Hot fixes after the first real imports (2026-11-25)

The maintainer's first import on the Mac, about 150 PDFs, found what the synthetic family had not:

- **`20261125-01` No PDF card in the wizard.** Collectors are found through entry points that pip
  records at install time, and an install from before the branch had none for `pdf`. Caixa's own
  collectors now load whatever the install recorded, and `caixa doctor` says when to install
  again.
- **`20261125-04` numpy.** The import stopped at once: numpy was used but never declared, and the
  container had it from other packages. It is now declared, a test fails on any import that is
  not, and the doctor and the import itself check the packages first. (This ticket was first
  numbered `-01` as well; two sessions had picked the same number.)
- **`20261125-03` One error, one document.** An hour in, a model answered an author's evidence with
  a list, and that one answer ended the job before embedding and drawing. Wrong shapes are now
  retried and reviewed. An unexpected error now stays with its document, or with its stage, which
  becomes a warning while the pages are still drawn.
- **`20261125-02` The session log.** More than 70% of documents ended in Unrecognized, and nothing
  said why. Every document job now writes an owner-only log in `.caixa/logs/sessions/`, with a
  `.jsonl` twin: what each stage decided about each document and why, then counts, reasons and
  times. `caixa documents log` shows it.

### Comparing the models (2026-11-27 and 28)

- **`20261127-01` `caixa documents prepare`.** On a real sample, a PDF's Author property was often
  the program that wrote it (`Brite:Bill`). Reading the page in order and taking the issuer from
  it filed 142 of 201. `prepare <folder> --out <path> --box <box>` does this beside the box,
  writing nothing to it.
  - Preprocessing runs once: reading order, OCR for a text layer that is not words, cover sheets
    skipped.
  - Apple Intelligence and the local model get the same pages and the same instructions.
  - Each model files into its own tree, and a report diffs the two.
- **`20261127-02` Author knowledge.** Gemma was careful: it named the real senders and left
  unreadable scans alone. Apple Intelligence filed almost everything, often under the customer or
  an invented name, and was not meaningfully faster. So corrections, renames and merges now write
  `.caixa/author-knowledge.json` (accepted authors, rejected names, and "use this instead"
  lessons), and `prepare` tells both models what it holds. The box's owner is never rejected.

### Organized file names (2026-11-28)

- **`20261128-01` `prepare --organized`.** Owners who already name their PDFs
  `(YYYY-MM-DD) Subject (Author) [Tag].pdf` keep their names. The name is read with no model, and
  only an impossible date, or one the page clearly contradicts, is replaced. The authors and tags
  in the names become the first whitelist in `.caixa/author-knowledge.json`. `prepare` was made a
  separate command to try PDFs without importing them; its logic is to be folded into the import.

### `prepare` folded into the import (2026-11-28)

`prepare` had been made separate only to try PDFs without importing them. Its logic now lives in
the import, in five tickets (`20261128-02` to `-06`):

- page text in reading order, and one rule for unreadable text;
- cover sheets left out for the model, and the bottom of the last page kept;
- no software names as authors, and a second look when the author or date is missing;
- author knowledge applied at filing and in reconciliation;
- organized names as an import option.

`prepare` itself became the import's dry run. It runs the real import in throwaway boxes, one per
model, and writes `(YYYY-MM-DD) PDF Import Preview.json` at the box's root.

### Hot fixes from the first full import (2026-11-29 and 30)

The maintainer imported about 2,100 of their own well-named PDFs with the `organized` option:

- **`20261128-07`** 493 documents went to Unrecognized although every name held its author: the
  reader expected it in one place. Every `( … )` after the date now names the author (of two
  different names, the last), every `[ … ]` is a tag, and the subject is what is left. 471 of the
  493 now give their author; the other 22 have no brackets.
- **`20261128-08`** Identical files shared one OCR working copy, which ended the import ("The copy
  of … does not match it"). Each file now has its own, a second copy is not OCR'd again, and a
  filing error stays with its document.
- **`20261128-09`** OCRmyPDF wrote its own metadata into the archived copy (macOS listed it as an
  author). The source's metadata is restored before the copy is validated and hashed, and every
  copy keeps the source's modification time.
- **`20261128-10`** OCRmyPDF's verdict and messages (a JPXDecode error named no file) are kept
  with their file in the run record and the session log.

The final full run found one more: pikepdf imported without an `except ImportError` guard, fixed
before the merge. Testing the import with identities assigned to the documents' authors moves to
`Istanbul/InterfaceUpdates`.

### Decisions (recorded in the Requirements)

- Folders are year and author; category and type are views.
- Names carry no tags.
- A document is applied when confident, otherwise it goes to review.
- PyMuPDF is used, under the AGPL (stated in NOTICE).
- Every record is in the master.
- `Unrecognized/` sits at the root of the PDF folder.
- Author pages are named after the author alone.
- Names are cut after 110 characters.
- OCR is in English by default.
- D26 amended (2026-11-25): the session log may hold extracted values, review reasons and timings;
  evidence quotes and raw replies are opt-in; page text, passages and summaries never.
- D28 (2026-11-27): `prepare` beside the box. D29 (2026-11-27): author knowledge. D30
  (2026-11-28): organized file names, the date the only part ever replaced. D31 (2026-11-28):
  `prepare` folded into the import, and made its dry run.

## InterfaceUpdates: the box's pages at scale (2026-11-30 to 2026-12-02)

Project files: [`docs/ai/Istanbul/InterfaceUpdates/`](docs/ai/Istanbul/InterfaceUpdates/), with its
completion report and testing guide.

### What we set out to do

After the first full import (about 2,100 PDFs) the box's pages needed to say what the box holds
and to stay small at 400,000 items and 5,000 identities: a dashboard, a sidebar of what exists,
identities (people and businesses) that every source links to, identity pages with their filters in
a left bar and one calendar, the names imports find matched to identities, a find box, and the
same pages from disk, with Caixa running and read-only.

### What went wrong the first time (2026-11-30 to 12-01), and what changed

Tickets 01–05 and the hot fixes 22–23 went as planned. Tickets 06–21 did not. The Requirements
turned "shell and sections" into a new subsystem that **replaced** Chattr's index and person pages
instead of extending them, and it was built in one unsupervised run. The result was neither the
old interface nor the approved mockups: the folding sidebar, the colours and the tools that appear
only when something is selected were lost; the PDF page, Names to match and the tiles did not look
like the mockups; "plan for future sources" became placeholder entries on the screen; nobody looked
at a screen; when the old tests failed they were retired without asking; and a completion report
was written for work nobody had seen. The maintainer withdrew tickets 06–21 on 2026-12-01 (the
code went back to `231478b`; the commits stay in the history, and parts were reused). What changed:

- **Build onto what exists** (D16): Chattr keeps drawing the index and person pages; Caixa extends
  them through hooks (`overview`, links, page links, categories).
- **The screen shows only what the box holds** (D17).
- **A UI review gate in every ticket that changes a screen** (D18): the ticket stops with
  screenshots (light and dark, from disk and with Caixa, beside the mockup and the page before),
  published as an artifact, and is done only after the maintainer approves.
- **No test is retired or rewritten without the maintainer's agreement** (D18).
- **Screenshots are artifacts, never files in the repository** (D22); the history was rewritten
  once to take the first ones out.
- **Reports follow approval.** This document and the completion report were written last.
- **Smaller runs:** one ticket at a time, up to its gate.

### What was built (tickets 01–12 of the restart, 2026-12-01 and 12-02)

| Ticket | What | Gate |
| --- | --- | --- |
| 01 | The sidebar regrouped (Caixa, Identities, Collections), shared with the document pages | approved |
| 02 | The dashboard: fixed-size cards, years with more than ten items, Needs you, Recently added; documents as a source | approved |
| 03 | Kinds: businesses squarer, People / Businesses chips on All and Unassigned, Is a person / business | approved |
| 04 | Filter by name, handle or alias; sort; letter rail | approved |
| 05 | The index's long lists as data: first screen in the page, the rest in `.data/` pieces, only the rows near the screen drawn | approved |
| 06 | The identity page: left bar, chips, one calendar by month, documents as entries, search inside the texts, Rename, Merge, names and handles | approved |
| 07 | The PDF page: one heat map, authors as tiles, years window, Tags with Or / And | approved |
| 08 | Names to match, a view with Match and one field | approved |
| 09 | The find box: from disk by first letter, served also inside messages, mail and documents | approved |
| 10 | Read-only reaches the pages; every page in every mode; the approved details kept as checks | approved |
| 11 | This documentation | read by the maintainer |
| 12 | Full-text search of messages and mail (`items_fts`, `caixa search`, `search.text`) | not a screen |

### Decisions (recorded in the Requirements)

D16–D22 above and D19 (the mockup as revised and approved), D20 (full-text search of messages is in
this project), D21 (a source the box holds is shown as a source everywhere). Chattr stays
independent of Caixa (R13): everything Caixa adds goes through the `overview` mapping, so Chattr alone
draws what it always did, and its tests were not changed beyond the five agreed below.

### Round two: one identity system (2026-12-02)

After the maintainer imported the real PDFs and used the box live, three things did not make sense:
the All view called the source "Documents" while everything else was named by its source; almost
every PDF was recorded as a business "with no rational justification"; and the PDF page's author
tiles counted documents their page did not show (a tile said 20, its page showed 1 or 2). The cause
was one design mistake, which the project briefing had invited: **a PDF's author was treated as a
different kind of thing from an identity**, though it is only a name found for one in the PDF's
metadata. Round two (D23 to D28, R17 and R18) takes the second system out instead of patching it.

| Ticket | What changed |
| --- | --- |
| 01 | The source is named PDF in the All table, the Dashboard card and the chart (D28). |
| 02 | Nothing is created for a PDF author: it waits in Names to match until it matches an identity by exact name or alias, or you match it, and then takes that identity's category and subcategory. Business is a category (the chips and "Is a person / business" are gone). The 300 identities the first import made by itself go back to be matched (`caixa identities cleanup`, asks first, `--dry-run`). |
| 03 | Every identity is on the index whatever its source: identities with only documents are tiles with pages (Chattr's `extra_people`), documents are counted in every tile and page, and a name nobody has matched is an Unrecognized tile named, merged or kept like a handle (service `PDF`). Matching links the documents before the pages are drawn. |
| 04 | The PDF page is a list of documents: rows with the identity's category, category buttons that count what they show, pieces of data read near the screen (2,000 documents are as light as the index), Correct on the row. No author tiles or pages. |
| 05 | Names to match: **Match all that have a suggestion**, only the same name or the same without a company suffix, asks first, each row with Undo. |
| 06 | This documentation. |

The maintainer approved the gates of tickets 01 to 03, agreed the rewrite of the tests that pinned
the author tiles and pages (25 tests across Python and the browser, listed on ticket 04), and then
removed the gates for the rest: tickets 04 to 06 closed on their tests. A decision worth keeping:
**counts on a screen are counted from the same list the screen draws**, so the number and what it
leads to cannot differ (the tile and its page; a button and its rows).

## Social: Facebook and Instagram posts (2026-12-10)

**Board:** `Istanbul/Social` (15 tickets, on `2026-Istanbul/Social`). **Briefing and Requirements:**
the maintainer's *Social Media Export — Structure & Post Extraction Guide* and the decisions of
2026-12-10 (D1–D18).

### What we set out to do

Take the owner's own posts from a Facebook and an Instagram export and make them something a family
can browse off-platform, for good: the photo and video posts, albums and stories that carry context
(a first birthday, a trip), filed once by date with the date and place inside each picture, with
the people in them linked to the box's identities. Twitter/X is the next round.

### What was decided before any code

- **Only the owner's original content.** The guide's own rules (no link-shares, no statuses) were
  questioned, and kept: years later a status is mostly noise without context, while a post with
  pictures carries its own. Comments were dropped entirely once it was clear the export holds only
  the owner's comments on *other people's* posts, without those posts; reshares, posts on other
  people's profiles, likes and IP addresses went too.
- **One copy, the post's date.** Pictures are filed the way Chattr files pictures (JPEG for HEIC, PNG
  and WebP; `DateTimeOriginal`; one copy per SHA-256), always dated by the post (the export has no
  original EXIF), with the GPS written in: in a personal box a place is context.
- **A domain of Caixa's**, like Documents: readers into one shape (so Twitter/X joins as one more
  reader), posts and pictures as items (so totals, the timeline and full-text search just work),
  friends and tags as found names (the Names to match rule: nothing guessed).

### What was built

Synthetic exports for the fixture family shaped as the guide describes (and the same export a year
later); migration 10; the Facebook and Instagram readers (exports found from a zip, a folder, a folder
inside one or the parts of a split export); filing on the Workers setting's threads with exiftool and
Pillow, thumbnails in `.data/social/`; the two importers with **Import messages**, re-import and undo;
people (friends, followers, tags) matched by the rule, by hand, or by dragging onto a category; the
left bar's **Social** section as a tree; a card per platform on the Dashboard; each platform's
dashboard, Posts (heat map, years, cards, lightbox), Photos (albums, the lightbox within an album),
Videos and Friends or Followers pages; posts and albums in the find box; a Social group on an
identity's page; every Social page checked from disk, served and read-only in a real browser.

### What went wrong, and what it taught us

- **Time zones in tests.** Several first expectations assumed the fixture family's US Eastern time;
  the container runs in UTC, and the pages and file names follow the computer's zone, as they
  should. Tests now pass a zone where they mean one, and otherwise match either.
- **A rebuilt table with foreign keys on.** Widening `found_names`' sources by dropping and recreating
  it would have cascade-deleted every found name's links; the migration fills new tables, drops the
  old child then parent, and renames.
- **Copies of the inputs.** Chattr keeps its own copy of the links a person's page is given (for
  drawing in parallel), keeping only the keys it knew; a new key (`source`) silently vanished there.
- **Screenshots find what tests do not.** A cover-less Timeline album, a left bar that could not scroll
  once Social's tree opened, and the export's label "Videos" as every video's caption were all seen
  first in screenshots.

## PerfPhaseA: Python, SQLite, rendering and UI performance (2026-12-10)

**Board:** `Istanbul/PerfPhaseA` (11 tickets, on `2026-Istanbul/PerfPhaseA`). **Briefing, Requirements and Decisions:**
[`(2026-12-10) PerfPhaseA.md`](docs/ai/Istanbul/PerfPhaseA/(2026-12-10)%20PerfPhaseA.md),
[`(2026-12-10) PerfPhaseA Requirements.md`](docs/ai/Istanbul/PerfPhaseA/(2026-12-10)%20PerfPhaseA%20Requirements.md), and decisions
D1–D4 (keep HTML templates and `chattr-cli rebuild` untouched for now; clean break to `"v2:"` pre-render
fingerprints; dependency-free vector indexing ahead of Stage 2's custom LLM store; branch `2026-Istanbul/PerfPhaseA`
from `working`).

### What we set out to do

Profile and fix the structural Python, SQLite, rendering, I/O, HTTP, and browser UI bottlenecks identified across
`caixa` and `tools/chattr` before importing full real archives or considering Rust extensions — keeping Chattr
standalone (zero imports from `caixa`) and leaving generated box HTML structure (`LAYOUT = 2`) unchanged.

### What was built

- **Synthetic benchmark harness (Ticket 1):** Deterministic generator and timing runner (`tests/perf_benchmark.py`)
  creating 600 identities, 2,500 mail/message threads, 1,000 attachments, 600 PDFs (1,200 chunks), and 250 pending
  names (3,100 rendered pages, 9,903 items) to measure baseline and post-change wall times.
- **SQLite indexes & WAL mode (Ticket 2):** Additive migrations and WAL mode across `caixa.sqlite` (Migration 11),
  `chattr.sqlite` (Migration 7 + WAL + `?mode=ro` read-only support), `mail/index.sqlite` (in-place additive indexes
  preserving all sources), `library.sqlite`, and `jobs.sqlite`, with read-only compatibility on un-migrated boxes.
- **Linear queries, >32k chunking & streaming hashes (Ticket 3):** Eliminated O(N²)/N+1 queries in author/tag linking,
  identity listing, and service people queries; chunked `IN (...)` queries past SQLite's parameter limit in mail import
  and people removal; two-step `summaries.pending()` filtering; grouped aggregation + covering-index `EXISTS` checks in
  `maintenance._rows()`; streaming SHA-256 in Chattr inputs, blobs, and Caixa parsers without whole-file reads.
- **`"v2:"` pre-render fingerprints & persistent read-only worker pool (Ticket 4, D2):** Replaced post-render `v1` hashes
  with `"v2:"` pre-render input fingerprints covering every page input (messages, attachments, reactions, handles/people,
  summaries, `page_links`, `identity`, `identity_documents`, templates), skipping unchanged pages before rendering and
  reusing a persistent read-only `ProcessPoolExecutor` with one `Renderer` per worker.
- **Single-pass publish, deferred mail-import publish & SQLite `_stats()` (Ticket 5):** Returned rendered page paths from
  `commands.publish()`, dropped redundant `Renderer(db)` and `draw_documents()` passes in `_Chattr._publish()`, moved
  final publish after `_summarize()` in `_mail_import`, and read attachment sizes from SQLite in `_stats()`.
- **Incremental & parallel attachment filing (Ticket 6):** Memoized image dimensions (`w`, `h`) in
  `attachments.processing_info` for `_mail_noise()`, skipped disk probes on unchanged filed rows, parallelized
  Pillow/FFmpeg/ffprobe conversions, and added a persistent `exiftool -stay_open` session helper.
- **Collector & mail parser throughput (Ticket 7):** Bulk SQL attachment joins plus handle/group caches in iMessage,
  cached directory maps in Google Voice and Voicemail, single-pass offset-based `MboxParser` (removing `get_message()`
  for `From ` parsing and passing byte offsets to workers), and contiguous range checks in `mail/write.py`.
- **PDF, OCR, validation & local AI throughput (Ticket 8, D3):** Pre-OCR `source_sha256` dedup, cached `ocr.tools()`
  probe, OCR-page-only pixel-diff validation (with skip flags for throwaway `library/analyze.py` copies), single-pass
  SHA-256 on organized imports, non-blocking `FIRST_COMPLETED` worker refill in `in_parallel` while preserving
  consecutive-failure stops, single-pass NFKD normalization and run-level `knowledge` reuse in `enrich`, persistent HTTP
  keep-alive in `OpenAICompatibleTranslator`, `select`-based read timeout + leak-free slot cleanup in
  `apple_intelligence.py`, and `np.argpartition` top-k search in `documents/search.py:_close()`.
- **Web server, box scripts & React UI responsiveness (Tickets 9–10):** Removed `_box_file()`'s eager 2 MB read,
  cached `page_scripts()` by mtime in `_box_page()`, added weak `ETag`/`304`, `Cache-Control: no-cache`, and gzip
  compression while keeping `/api/caixa/*` at `no-store`, added `/api/caixa/events` SSE updates in `index.js` replacing
  700 ms `jobs.list` polling, debounced filters with cached folded text and `requestAnimationFrame` marquee rect caching
  in box JS, windowed `MailList.tsx` above 200 rows, paginated and memoized `LeftoversSection.tsx` past 300 rows, and
  rebuilt `caixa/data/web/`.

### Synthetic benchmark comparison

Measured with `.venv/bin/python tests/perf_benchmark.py --people 600 --threads 2500 --pdfs 600 --attachments 1000 --found-names 250 --workers 4` (`3,100` pages, `9,903` items, `600` documents, `1,200` chunks):

| Stage | Ticket 1 Baseline (s) | Post-PerfPhaseA (s) | Speedup |
| --- | ---: | ---: | ---: |
| `build_fixture` | 0.5978 | 0.5944 | 1.01x |
| `link_documents` | 0.8573 | 0.0526 | 16.30x |
| `publish_initial` | 5.7184 | 3.6364 | 1.57x |
| `publish_incremental_3` | 5.4512 | 1.1929 | 4.57x |
| `publish_index_only` | 1.3593 | 0.4630 | 2.94x |
| `list_names` | 1.0623 | 0.1533 | 6.93x |
| `maintenance` | 0.0207 | 0.0199 | 1.04x |
| `search_documents` | 0.0053 | 0.0052 | 1.02x |
| `search_text` | 0.0147 | 0.0141 | 1.04x |

### What benchmarking and verification caught

- **Transient `DISTINCT` subqueries can beat indexed `EXISTS` — backwards.** Ticket 3 initially converted three
  `EXISTS (...)` checks in `caixa/documents/maintenance.py:_rows()` into `LEFT JOIN (SELECT DISTINCT item_id FROM ...)`
  subqueries. The post-optimization benchmark caught `maintenance` regressing from `0.0207s` to `0.0473s` because SQLite
  materialized three transient tables per query. Keeping grouped aggregations for `document_pages` and `document_tags`
  while restoring `EXISTS` checks backed by `chunks_by_item`, `document_fields_by_field`, and `document_runs_by_stage`
  cut `_rows()` from `0.0125s` to `0.0032s` and dropped `maintenance` to `0.0199s`.
- **Transient filing flags leaked into `"v2:"` fingerprints.** Filing set `_stationary = False` on newly written
  attachments on run 1 and `_stationary = True` on run 2, forcing every untouched attachment page to redraw once after
  an import. Ignoring `_`-prefixed keys in `_page_fingerprint()` and popping `_stationary` at the end of `file_attachments()`
  fixed `tests/test_redraw_log.py` and trimmed `publish_incremental_3` from `1.2422s` to `1.1929s`.
- **Idle WAL databases create `-shm`/`-wal` even under `?mode=ro`.** Opening an idle WAL `chattr.sqlite` with
  `immutable=1` (only when neither `-wal` nor `-shm` exists on disk) prevents `sync_chattr` and read-only
  `DatabaseManager` opens from leaving `-shm`/`-wal` sidecars next to clean copies or failing on read-only media.
- **Symlinked `TMPDIR` on macOS hides PNG intermediates from Tesseract.** Resolving `TMPDIR` via `os.path.realpath`
  prevents `ocrmypdf`/Leptonica errors when `/tmp` is symlinked to `/private/tmp`.

## qfoto: photos (2026-12-24)

Project files: [`docs/ai/Istanbul/Phase1.5/qfoto/`](docs/ai/Istanbul/Phase1.5/qfoto/). The tool:
[`tools/qfoto/`](tools/qfoto/).

### What we set out to do

Photos are where a family's story is, and the best of it is in their metadata: who, where, what was
happening, written there by someone over years. We found no open source tool that puts that first *and*
leaves something an heir can open with nothing installed. An open source project should not send its users to a paid app
for it either. So qfoto is to photos what Chattr is to messages: a tool of its own, useful without Caixa,
under the MIT License, developed here and mirrored to its own repository.

### What was built

- **A Master Folder** of photos and videos filed by date, each copy checked byte for byte. HEIC, RAW and
  TIFF come in as JPEG; their originals are never removed. `import`, `scan`, `rebuild` and `serve`.
- **Everything the standard metadata says** (67 tags of EXIF, IPTC and XMP, sidecars, the nested tags of six
  programs, face regions) in an SQLite database described column by column. Where sources disagree, one
  order decides and the others are kept.
- **A static gallery,** in Nord, light and dark: narrowing down on the left, metadata on the right, the
  photos between, a detail view and a map of its own. One query, in the page's address, runs the panels,
  the search box, smart albums, the map and links from elsewhere.
- **The same gallery served,** where smart albums and albums can be made and changed.
- **What Caixa will build on:** lasting links to a photo, pictures of faces, a file that says which names
  are one person and where their page is, and Python calls.

### What building it taught us

- **Speed first, and measured.** The first five tickets built the made-up library of 200,000 photos and a
  bare gallery, before any feature. Later tickets measured again, and several found something: sorting
  by comparing, joining text in the browser, drawing what cannot be seen yet, a map drawn twice in one
  frame.
- **Slow the computer down.** Most of these passed at full speed. With the browser slowed six times, they
  showed as what would hold up an older laptop.
- **A page can only be so tall.** Browsers stop short of what 200,000 large photos need; the grid keeps the
  difference itself.
- **Stop it everywhere.** The import's test ends the process before and after each step, 36 cases, and runs
  it again. It found a sidecar left behind by a move, and faces never made.
- **A helper outlives its parent.** exiftool processes went on after a killed test run; after some hours of
  work there were 700. Each one now looks whether the qfoto that started it is still there.
- **What is only in the database is lost with it.** Writing down "the database can be made again" and then
  testing it found the one thing that could not: the first fingerprint of a photo edited elsewhere.
- **Run it all somewhere else.** The project's whole verify command, in an environment without one optional
  package and beside Chattr's tests, found what each ticket's own runs had not: tests that cannot live beside
  another tool's, and an error in the map when the window changes its size at the wrong moment.
- **An outside check sees more.** After every screen had been looked at, an accessibility checker still found
  white on Nord's own blue too faint, and photos off the screen read aloud.

## Phase1-QfotoIntegration: photos in the box (2026-12-25)

Project files: [`docs/ai/Istanbul/Phase1-QfotoIntegration/`](docs/ai/Istanbul/Phase1-QfotoIntegration/). The code:
`caixa/photos/`, `caixa/collectors/photos.py`.

### What we set out to do

One person, one page: what someone wrote, the documents that name them and the photos they are in, together. And
both ways, from the page to the gallery and back, with nothing running.

### What was built

- **Import, undo, scan, rebuild and maps** of photos in Caixa's window, with its Workers and its Stop. A library
  made with qfoto comes in whole, albums and all.
- **The people in photos as identities**: known names join theirs, new ones are identities by themselves, in the
  category their nested tag names, and close ones are asked about in Names to match.
- **Photos on the pages**: the left bar, the dashboard, a row of the latest and an entry for each day on someone's
  page, and faces in place of initials.
- **What stays apart.** Everything about photos is in qfoto's database and nowhere else; Caixa keeps who is who. qfoto
  gets one file from Caixa (who the people are and where their pages are) and knows nothing else of it. Caixa uses only
  what qfoto promises ([Using qfoto from another program](tools/qfoto/docs/Using%20qfoto%20from%20another%20program.md)).

### What building it taught us

- **A folder people put things into is not ours to empty.** Undoing an import took out whatever had come into the
  box since, photos put into `Photos/` by hand among it. Undo of photos is now qfoto's, which knows what it brought.
- **"Cannot be undone" has to hold for an import that never finished.** An import that deletes originals, stopped
  half-way, could still be undone, and with it the only copies. The import of organized PDFs had the same hole. It is
  now said before the first original goes, not at the end.
- **Serving a new folder opens all of it.** The library's database and settings could be had at Caixa's address until
  a test asked for each file that nobody should get.
- **Test each page where people are.** The index had been far too wide in a narrow window, and an identity's page all
  but unreadable there, since the left bar was redrawn. Nobody had looked at them at that size again.

## Phase1QAudio: music and spoken word (2026-12-25)

Project files: [`docs/ai/Istanbul/Phase1QAudio/`](docs/ai/Istanbul/Phase1QAudio/). The tool:
[`tools/qaudio/`](tools/qaudio/).

### What we set out to do

What someone listened to says much about them, and little of it is left: it lies in a program's own library, or was rented. qaudio is
to music what qfoto is to photos: files in folders that last, everything their tags say in a readable database, and a player
that opens with nothing running. Old radio shows and other spoken word need nearly all of the same, so it is one tool: a
**vault** has a purpose, and a purpose is a small file that says what stands in the centre, how files are named and how it plays.

### What was built

- **Vaults** of music filed by artist and album, and of spoken word filed by show and date; or a folder used where it lies, in which
  nothing is touched. What every browser plays is kept bit for bit, the rest becomes FLAC or AAC.
- **A song is known by its sound,** the fingerprint of the bytes that hold it. Playlists, stars and plays hold on to that, so a corrected
  tag or a moved file loses nothing.
- **A player,** in Nord, light and dark: an artist's page, search by word and field, a queue, playlists in JSON, speeds and a place to go on
  from for episodes. From the folder, or served, when it can also write and joins songs to the exact sample.
- **Texts and pictures** from MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons, as `about.md` beside the music, through templates.
- **What Caixa will build on:** lasting links, a file that says who is who and leads back, and Python calls.

### What building it taught us

- **One thing to know a file by, decided first.** Nearly every promise ("no playlist loses an entry", "nothing counts twice", "the database can
  be made again") rests on the sound's fingerprint. It was worth the first tickets.
- **What is only in a name is lost with it.** An episode's number that stood only in the file's old name went at a rebuild. The whole suite
  found it ten tickets later; now it is run at the end of each ticket, with its parts side by side in under a minute.
- **A reader that is nearly right is the wrong one.** The library that reads tags joins names that must stay apart. qaudio reads the three
  usual kinds itself, and leaves it the rest.
- **Take the right one, or none.** Many artists share a name. A look-up counts only when an album here is theirs; all others wait for a person.
- **Silence can be measured.** The tests listen to what is played and count the samples between two songs, instead of trusting the code.
- **Walk the whole way in every size.** With the queue open, an upright tablet had no room left for the page. Each ticket had looked at the
  queue, and each at the tablet.

## Phase1-QaudioIntegration: audio in the box (2026-12-27)

Project files: [`docs/ai/Istanbul/Phase1-QaudioIntegration/`](docs/ai/Istanbul/Phase1-QaudioIntegration/). The code:
`caixa/audio/`, `caixa/collectors/audio.py`.

### What we set out to do

What someone listened to, in the box with the rest: any number of vaults, each known by its name and its type, played from the
box's index and found from its find box. Nobody in them becomes an identity.

### What was built

- **Import** of whole vaults, of several at once, and of plain folders; copied or moved; with a preview, a Stop and an undo. An
  importer can now look at a folder first and ask what depends on it (`Collector.ask`, `import.ask`), which any other may use.
- **Pages:** a group in the left bar, a card for each vault, and artists, albums, songs, shows and episodes in the find box, whose
  pieces are loaded by letter: with 100,000 songs the index opens in 30 ms, as a small box does.
- **The player**, served under a policy of its own, with what a person does in it kept by qaudio's own code.
- **A second lane for jobs.** Looking up waits for the network for an hour or more and hardly uses the computer, so it runs beside the others.
  A job with the audio itself has the vaults to itself: looking up steps aside for that long, and goes on after.
- **What stays apart.** Every fact about audio is in the vaults and nowhere else; Caixa's database got no table. Caixa uses only what qaudio
  promises ([Using qaudio from another program](tools/qaudio/docs/Using%20qaudio%20from%20another%20program.md)).

### What building it taught us

- **Look first, then ask.** One question depends on what the folder is. Asking all of them of everyone would have had people name a
  vault that has a name.
- **A second lane shows what the first one took for granted.** Undo, reset and closing had each relied on nothing else running.
- **A list kept in a test goes stale unseen** when only a ticket's own tests are run. The list of the worker's methods lacked two for five tickets.

## QVideo: music videos and home videos (2026-12-29)

Project files: [`docs/ai/Istanbul/QVideo/`](docs/ai/Istanbul/QVideo/). The tool: [`tools/qvideo/`](tools/qvideo/). In Caixa:
`caixa/video/`, `caixa/vaults/`, `caixa/photos/videos.py`.

### What we set out to do

Videos are of two kinds that have little in common. A music video belongs to its artist, as a song does. A home video belongs to a day and to
whoever is in it. One tool holds both, each in vaults of its purpose, and the box takes the second kind as it takes photos: the people in
them are its identities. Tool and integration were one project this time.

### What was built

- **qvideo**, in the way of qfoto and qaudio: a tool of its own, MIT, with a page that opens from the folder. It reads a file's name as people
  write it, by brackets, and never renames or converts a file. A tag that nobody has explained is asked about once.
- **Stills and strips** made when a video comes in, so that a page of 50,000 opens without touching a film.
- **`caixa/vaults/`**: what audio and video have in common in a box (import, undo, pages, find box, player, Settings) is one piece, and each
  of them says only what is its own.
- **The people in home videos as identities,** beside those in photos: one name, asked about once, whichever it was found in first.
- **Photos and videos part.** An import of a folder sends each to its place, and one undo takes both out. The videos among the photos of an older box move
  when its owner says so, with all that was known of them. qfoto learned to leave videos, to tell the clip of a Live Photo from a video, and to give videos away.

### What building it taught us

- **Kill it at every step.** Moving the videos of a photo library was ended at 13 points and started again. One of them left the sidecar of a video in
  both places, which no other test had shown.
- **What the browser says it plays, it may not.** qvideo's own film of each kind, played in a browser, corrected the table that was written from
  documentation.
- **The third of a kind shows what is common.** With photos and audio alone it was not clear which parts of the integration were the same; with
  video it was plain, and audio now shares most of its code with it.
- **A rule that nobody checks is broken again.** The tests of all tools run together, and a helper of a name that another tool has too is then the
  other's. That was known since qaudio, and qvideo did it again, unseen until the whole suite ran at the end. A test says it now.
- **A name in a bracket is not a person yet.** "Lake House" stands where "Ana Silva" does. Asking once, and keeping the answer for both the videos and the
  box, was less work for people than any guess.

## Issues we ran into, and what they taught us

### InterfaceUpdates

| Issue | Cause | What we did |
| --- | --- | --- |
| Tickets 06–21 gave a third thing, neither the old pages nor the mockups | A subsystem replaced the pages, built unsupervised, never looked at | Withdrawn; build onto what exists; a screenshot gate in every ticket (see above). |
| Plans were written after the code (the lint caught it twice) | The work started before the ticket's plan | The plan is written first, then code, ticket by ticket. |
| Screenshots in the repository made it heavy | A gate step kept them in the ticket folder | Removed with a history rewrite; D22; `tests/test_repository_hygiene.py` fails if one is tracked. |
| Five tests pinned the old person page (script counts, the old Years bar) | A third script and a new bar | Replaced with the maintainer's agreement, noted on the ticket. |
| Two lists in tests were stale and nobody knew (the worker's methods; the page scripts' hashes) | They were run only when their file was run | The script list is read from `web.PAGE_SCRIPTS`; the methods list was brought up to date. |
| A tile said 20 documents and its page showed 1 or 2; almost every PDF was a business | The author was a second kind of identity, made automatically, counted from one list and shown from another | One system (round two): a name found for an identity, the same counts everywhere, Business a category. |
| A new method `identities.match_sure` never ran in the browser | The web server accepts only letters and dots in a method name; the unit tests called the service directly | Renamed `identities.match.sure`; a test checks every method name can be asked for over the web. |
| After matching a name, the first Update the pages left its page undrawn and a change waiting | The documents were linked after the pages were drawn | The pages job links them first. |
| The list of rows drew one row too few after a filter | The window was placed before the chips above it moved the list | It is placed last. |
| `e2e-browse` "shows a generated page" failed now and then in full runs | It read the popup's address right after it opened; the identity page then tidies its own address (drops `?fresh=…`), so the test raced the page | The test checks the request that opened the window, not the address afterwards (2026-12-03). |
| Correct's Author could not be chosen from the identities, and a typed name that was no identity left the document with a name waiting to be matched | The field offered only what the document itself said; the typed name went through the automatic matching, which makes no identity | The field also offers every identity; a name that is an identity (its name or an alias) files the document under it, and one that is none makes a new identity (2026-12-03, a maintainer's request). The selection squares are larger, with a darker line (#3B4253) round an inside of #434D5E. |
| After Apply in Correct the form stayed open with "22 documents filed", and the new squares did not show | The form was never closed; the squares' style is in the page itself, which is drawn at Update the pages (every answer already carries `Cache-Control: no-store`, so it was not the browser's cache) | The form closes and a note over the page says how many documents will be shown as corrected at the next Update the pages (2026-12-03). The new style appears once the pages are updated. |
| Generic authors such as Cover or Misc grouped documents that have nothing to do with each other, and identities could only be merged one name at a time from the list | No way to say a document has no author, and the PDF page only listed rows | `documents.ungroup` (a document has no author: filed in Unrecognized, not given one again) and a People view of the PDF page, with a field and drag-and-drop to merge (2026-12-04, a maintainer's request). A title, type or date given to a document that still waits for its author is shown at once (it used to show only after the author and date were given). |
| A maintainer saw none of the PDF page's new buttons (the switch by the search bar, Select all, Ungroup), and the new squares' style, after several updates | Whether a box's pages were drawn by an older Caixa was decided by a fingerprint of Chattr's templates alone; the PDF page's own templates (`caixa/documents/templates`) were not in it, so its page was never redrawn (only its script is brought up to date when served), and a box of PDFs alone has no messages to redraw | The documents' templates are part of the fingerprint (`chattr.pages.EXTRA_TEMPLATES`), and opening a box of PDFs alone draws its documents' page again when it is old (2026-12-04). Ungroup is also on the people page, in Unassigned and Unrecognized, where it was looked for. |
| The list/people switch was out of sight, and the date of a row was cut off | The switch was pushed to the page's far right edge, past a narrow window; the larger selection squares took the date's room | The switch sits right beside the search box, and the date column is wider (2026-12-04). |
| Documents assigned to the owner's own identity never appeared on it, and documents were linked to identities that were only named in them, mostly wrongly | The owner was left out of every document link ("every document is theirs"), and a name the model found written in a document was matched to any identity of that name or alias with no check that the document was about them | The owner is linked as the author of what they wrote (not for being named). Names found in a document link nobody unless the setting *Link a document to the people it names* is on; it is off by default (2026-12-04, a maintainer's report). Pages are redrawn once on opening (`DRAWING` 3). |
| PDFs imported under different rules (provisional authors from properties, models, OCR, model tags) left a box a mess, and "reverse the import" seemed to do nothing | Only the newest import can be undone, and an import that brought nothing new (the same folder again) undoes to nothing, so the earlier one stayed; the organized option still ran a model and OCR | An **organized only** import (the wizard's checkbox): only `(YYYY)`/`(YYYY-MM-DD)` + `(Author)` names, the name is the truth, no OCR, no model, tags only from names, each original deleted once filed (not undoable), and **Remove the PDFs** in Settings (`caixa documents clear`) to start again (2026-12-04, a maintainer's request). |
| After `caixa documents clear` the PDF entry stayed in the sidebar and led nowhere | The clear queued a redraw job; the command line has no worker to run one | The pages and the index are drawn inside the call (2026-12-04). Run `caixa documents clear` again on a box already cleared to draw what is stale. |
| The heat maps were garish yellow-orange in four fixed steps, and one colour in practice (a few busy months put every quiet one in the first step) | Four shades cut at quarters of the busiest month | Seven blues (`--heatmap-1..7`, the maintainer's values, lighter for fewer and darker for more in both themes), the shades spread by `chattr.pages.heat_levels` (rank and log size of each month among the months drawn), on the PDF page and on an identity's month map. The person pages' day calendars keep their orange (2026-12-05). |
| `caixa serve` opened a sign-in link in the default browser (Safari) and printed no address a second browser could use | A one-time-looking ticket and a session cookie guarded every answer, and the printed address carried no ticket | Dropped (2026-12-04, a maintainer's request): no sign-in, the address opens in any browser on this computer. What stays: 127.0.0.1 only, the Host check, JSON-only changes from the window itself, and no answer to a page of another site (`Sec-Fetch-Site`), so a web page you visit cannot read the box. |
| After merging old identities that had documents, the PDF page named the merged names and their pages were "not in the box"; a second merge said there was no such person | `people.join` merged the identities but, unlike `people.merge`, did not make their documents' authors take the identity's name or refile them; the PDF page then showed the author's own name | Join does what merge does; a row names its identity; the message says to Update the pages; `caixa identities refile` repairs a box merged before (hot fix, 2026-12-03). |
| A class name (`cell`) was used by the tiles and by a new table | Styles are global to the page | Renamed; look at every new screen beside the old. |
| Rows were 3 px tighter and a heading sat inside the card in long mail lists | A fixed row height for drawing only what is on screen | Found by comparing before and after in the gate; matched to under a pixel. |
| `caixa serve` printed no link when the pages were being drawn again at start | A job takes over `sys.stdout`; serve read it afterwards | Serve keeps its own stream; a test of its own. |
| A second server on the same box never printed its link in a test | The first was still running | A server that will not stop is killed before the box is reused. |
| A link to `#names` in a test did nothing | A change of address with only a hash does not reload | The test reloads. |

### Phase 1.5 - PDF

| Issue | Cause | What we did |
| --- | --- | --- |
| Git's identity in the container was "Claude" again | The container's restart reset it, as in Phase 1.5 | Set to the maintainer before the first commit, and checked at each restart. |
| A failing model made every document wait out its retries | Each document retried on its own | Reading stops after two failures in a row; the rest wait. |
| Undo could not restore a file replaced in place by OCR | Undo followed moves, not rewrites | `undo.keep_file` keeps the earlier copy. |
| A natural question found nothing | Full text asks for every word, including "how" and "was" | Questions match any of their content words. |
| A search could hang for two minutes on a stalled model | The embedding call's timeout was meant for batches | Searches wait 10 seconds, then search by words alone. |
| The docs promised owner-only working copies that did not exist | A requirement with no test | Built, with a test; a privacy test also proves no page text reaches a log. |
| No PDF card in the wizard on the Mac | Entry points are recorded at install time, and the install predated `pdf` | Caixa's own collectors always load; the doctor says to install again. |
| `No module named 'numpy'` on the Mac | numpy used but never declared; the container had it from elsewhere | Declared; a test checks every import; packages checked before an import starts. |
| A real import died an hour in, leaving most documents in Unrecognized | A list where text was expected, and one document's error ended the whole job | Shapes checked; an error stays with its document or stage. |
| 70% of real PDFs in Unrecognized, with no way to see why | Decisions were visible only in the database | The session log. |
| Bills filed under `Brite:Bill` | The PDF's Author property names the program that wrote it | `prepare` takes the author from the page. |
| `prepare` asked Apple Intelligence twice | Automatic chooses Apple for reading | The second run uses the endpoint in Settings. |
| Two sessions gave two tickets the same number | Both picked the next free id on their own copy | One was renumbered (`20261125-04`). |
| A Chattr test passed or failed depending on the computer and the test order | The `missing` test followed the machine's own `~/.chattr.json`, and the rebuild tests wrote one pointing at a pytest folder | Each test has its own home and Chattr folder (merged from `claude/nifty-hawking-u8grqz`). |
| The test suite could hang | `chattr serve` prints its link without flushing, and a test reads it from a pipe | Run with `PYTHONUNBUFFERED=1`; the fix is in the backlog. |
| 493 well-named PDFs in Unrecognized | The reader of organized names expected the author in one place, a rule the maintainer never set | Authors and tags read wherever they are; D30 amended. Ask before narrowing what the owner's data may look like. |
| An import ended at the last document | Identical files shared one working copy | One working copy per file. |
| OCRmyPDF named as an archived copy's author | OCRmyPDF writes its own metadata | The source's metadata restored before validation and hashing. |
| The full suite ran too long to run after every change | 2,200 tests take about ten minutes | Targeted tests per change; the full suite only when the maintainer asks, at the end. |



### Phase 1.5, in the order they came up

| Issue | Cause | What we did |
| --- | --- | --- |
| The Apple helper would not build on the maintainer's Mac | An old Swift 5.0.3 toolchain selected by `TOOLCHAINS` | Build with `xcrun swift`, drop `TOOLCHAINS`, require Swift 6.2, say which version was found. |
| New index features (chevrons) did not appear | The browser cached the page; pages drawn by an older Caixa kept their old contents | Pages carry the fingerprint of what drew them and are redrawn on opening; each opening uses a fresh address. |
| A category change was sometimes undone | A redraw re-applied `owner.json` while people were being sorted, reading its previous version | Caixa no longer re-applies a version of the file it wrote itself, except when opening a box or resetting. |
| A larger mbox stopped with `UnicodeEncodeError … surrogates not allowed` | Bytes the mail's charset could not explain arrive as stand-in characters that UTF-8 refuses | Recover them (UTF-8, else Windows-1252), "�" only when nothing fits; headers read from their raw form; the database repairs any record. |
| Deleted people came back in Unrecognized | Removal left mail alone (a Phase 1 rule), so their threads were filed under their bare address | First fix deleted their mail; **that was the wrong rule** (the maintainer wants every mail kept) and was reverted before it reached the box. Now their mail stays under `People/Removed/Mail/<Account>/` and no tile comes back. |
| The calendar between years made long pages unusable | One calendar per year inside the messages | One calendar block at the top, a fold per year (a stopgap until person pages are redesigned). |
| Dropping one person on another did nothing in Safari | Their mail threads still named them as home, so the database refused to forget them (a foreign key); a drop on someone unnamed was refused | Mail threads follow a merge and let go on delete; `people.join` merges anywhere; failures shown in a dialog. |
| A mail import stopped with a voicemail error | Two workers storing the same attachment used one temporary file; Chattr blamed every missing file on voicemail | A temporary file per writer; the real file named in the message. |
| Changes could be made faster than Caixa drew them | Nothing showed the redraws running | A work bar that says what Caixa is doing and pauses changes; later replaced, for people changes, by batching. |
| The work bar unlocked too early, or let a second change in | A look at the queue begun before a change ended; a change chaining a step before its first request | Each change waits for its own job; a stale look is repeated; a change holds the lock from its first step. |
| Sorting one person took minutes on 48,000 pages | Every change redrew everything; the Workers setting was invisible | The redraw work above; batching; Workers in Settings. |
| Naming a number then deleting that person left the number | With batching, the name was never drawn into the archive before the delete | Deleting records the person's numbers and addresses too. |
| 17 commits were authored as "Claude" instead of the maintainer | A restart of the development container reset git's identity, and nobody checked it | Found at the release; the commits were re-authored as the maintainer (same contents and dates) and the branches force-pushed with the maintainer's agreement. |

### Patterns worth remembering

- **Look at the screen before calling it done** (InterfaceUpdates). Tests that buttons exist did
  not show a third interface; screenshots beside the mockup did, and found small things (a row
  3 px tighter, a hint that no longer applied) that no test would have.
- **Build onto what exists.** Extend a working page through its hooks; replacing it loses what it
  did without anyone noticing.
- **Derive lists from their source.** A test that copies a list of methods or scripts goes stale
  silently; read it from the code instead.
- **A global is shared by every thread.** A job that redirects standard output hides what the
  main thread prints meanwhile.

- **Real data finishes the design.** Both projects doubled their ticket count after the first real
  export. Plan for a hot-fix wave, and add every case real data shows to the synthetic fixtures.
- **Ask before changing what a person keeps.** The one revert of this project came from deciding
  what "delete" meant for mail without asking. When a change removes data, confirm the rule first.
- **Test the path the product uses.** Two bugs (the merge foreign key, the mail-only people) hid
  because tests built boxes a shortcut way that skipped the step that records mail homes. Tests now
  go through the same import the window uses.
- **Concurrency needs its own tests.** The attachment race and the work bar's polling races were
  found by forcing the interleaving in a test (a second writer finishing first; a check begun
  before a change ended).
- **Measure before optimizing.** The redraw's real costs (character-by-character escaping, path
  resolution) were not where intuition put them; profiling found them, and a benchmark script kept
  the numbers honest.
- **Check who is committing.** After any restart of the development environment, check
  `git config user.name` before the first commit: the authorship rule depends on it.
- **Browser-only behaviour needs a browser.** Safari's drag-and-drop could not be tested here
  (Chromium only); the maintainer's testing on Safari was the check.
- **Install the way the user does.** The development container hid two install bugs: numpy came
  with other packages, and a fresh `pip install -e` recorded the new entry points. Test the
  install script in a fresh environment, and run it again after every pull.
- **The whole test suite includes those of qfoto, qaudio and qvideo.** Their tests run with
  Caixa's: install them with `pip install -e "tools/qfoto[dev,raw]" -e "tools/qaudio[dev]" -e "tools/qvideo[dev]"`. A file that several of a
  tool's tests share needs a name no other tool has: another one of that name may be loaded in its place. They also use
  exiftool and FFmpeg; a test whose tool is missing is skipped and says so.
- **Make decisions visible before tuning them.** The session log turned "most documents are in
  Unrecognized" into reasons that could be counted, and `prepare` turned a hunch about the models
  into a diff.

---

## Where things stand

- **Version** 0.5.1 (Phase 1.5's release, tagged `v0.5.1`; Phase 1 was 0.5.0); Chattr 2.0.0.
  Phase 1.5 - PDF is complete and merged into `working` (2026-11-30), not yet released.
  InterfaceUpdates, with its round two (one identity system), is built on
  `2026-Istanbul/InterfaceUpdates` (2026-12-02), not yet merged or released.
- **Tests**: 2,368 Python tests, Caixa's and Chattr's (run with `PYTHONUNBUFFERED=1`; the full run
  of 2026-12-02, after round two, passed); 326 tests of the window (unit and end-to-end against the
  real `caixa serve` in Chromium, all passed on the same day). Before round two, InterfaceUpdates
  ran only the suites its tickets touched.
- **Tried on real data by the maintainer**: iMessage, Messenger, Google Voice, iPhone voicemail, Mac
  Contacts, a local translation endpoint, Apple Intelligence, and now mail: real mboxes of growing
  size, in a box of 48,000 pages. PDF documents: real imports of about 150 PDFs, then about
  2,100 well-named PDFs, and `prepare` comparing Apple Intelligence with Gemma.
- **Social** (`Istanbul/Social`, 2026-12-10) is built on `2026-Istanbul/Social`, not yet merged:
  the project's full run passed but for two tests that fail on `working` too (a PDF date read from
  a scan, and the Chattr mirror's history, which this container cannot fetch).
- **PerfPhaseA** (`Istanbul/PerfPhaseA`, 2026-12-10 → 12-11) is built on `2026-Istanbul/PerfPhaseA` (branched from
  `working`), not yet merged: `981 passed` in Chattr standalone tests (zero `caixa` imports), `75 passed` in post-fix
  targeted Caixa regression/perf/web-server suites (after fixing `_stationary` in `_page_fingerprint()` and idle-WAL
  `immutable=1` read-only opens), `315 passed | 105 skipped` in web unit/jsdom tests (Playwright E2E tests skipped
  because Playwright is not installed in `web/`), `mypy` unchanged at `41` pre-existing errors in `16` Caixa files (`0`
  new), and a prior full Caixa pytest run (`2,809 passed, 5 failed, 1 deselected`) whose only two PerfPhaseA failures
  were fixed and re-verified while the other three reflect environment state (`caixa/.venv` leftover scanned by
  `test_dependencies.py`, stale `.venv` entry points predating `social`, and hardcoded `PATH=/usr/bin:/bin` in
  `test_social_filing.py` hiding Homebrew `exiftool`).
- **qfoto** (`Istanbul/Phase1.5/qfoto`, 2026-12-24) is built on `2026-Istanbul/Phase1.5-qfoto` (branched from
  `working`), and merged into `working` with the project after it (2026-12-25): 616 Python tests and 124 of the gallery (in Node and in Chromium) passed. The
  maintainer has used it on a Mac with a real library and found the speed good (its ticket 05). All 29 tickets are done.
- **Photos in the box** (`Istanbul/Phase1-QfotoIntegration`, 2026-12-25) is built on
  `2026-Istanbul/Phase1-QfotoIntegration`, branched from qfoto's, and merged into `working` (2026-12-25). How its full run went is in its
  completion report.
- **qaudio** (`Istanbul/Phase1QAudio`, 2026-12-25) is built on `2026-Istanbul/Phase1QAudio` and merged into `working` (2026-12-25). How its full run
  went is in its completion report; what to try by hand is in its
  [testing guide](<docs/ai/Istanbul/Phase1QAudio/(2026-12-25) Phase1QAudio Testing guide.md>).
- **Audio in the box** (`Istanbul/Phase1-QaudioIntegration`, 2026-12-27) is built and merged into `working` (2026-12-27). How its full run went is in its
  completion report; what to try by hand is in its
  [testing guide](<docs/ai/Istanbul/Phase1-QaudioIntegration/(2026-12-27) Phase1-QaudioIntegration Testing guide.md>).
- **QVideo** (`Istanbul/QVideo`, 2026-12-29): qvideo and videos in the box are built on `2026-Istanbul/QVideo`. How its full run went is in its
  completion report; what to try by hand is in its [testing guide](<docs/ai/Istanbul/QVideo/(2026-12-29) QVideo Testing guide.md>).
- **Not yet tried on real data**: real videos, and artists looked up with the real sources; moving the videos out of a real photo library; qaudio with real radio shows; the photo gallery in Safari and Firefox; Facebook and Instagram posts (the maintainer has the archives); the new pages on the maintainer's real box and in Safari from
  disk; WhatsApp, Instagram, a vCard file, the faster-whisper backend,
  Windows, the Chattr mirror workflow, and parts of PDF documents (Safari's overlay, search by
  meaning, Ask, documents on person pages, with real data).

## Backlog

Items to plan into future projects. Each names where it came from.

### Next projects (Stage 1.5 and beyond)

- **PDF support**: complete in Phase 1.5 - PDF and merged into `working`; released after the
  maintainer tests it with identities in `Istanbul/InterfaceUpdates`.
- **`Istanbul/InterfaceUpdates`** (next): the box's pages at scale and identities, from the
  2026-11-30 design session.
- **The bake-off** between Apple Intelligence and the local models, scored from `prepare`'s
  reports and the session log's `.jsonl`, which first needs each document's item id (Phase 1.5 -
  PDF, `20261125-02`). Then: vision, and a memory of past layouts, for `prepare`.
- **Tune the preprocessing on real PDFs** (Phase 1.5 - PDF, D31): the unreadable-text rule, the
  cover-sheet rule (a first page under 40 letters counts as a cover for the model), and the
  instructions, using the dry run's preview to compare.
- Financial transactions from statements and bills, cheques linked to bills (the PDF draft's phase
  7); other document formats, each with its own collector (Phase 1.5 - PDF).
- For photos in the box, later: finding the same picture in both the messages and the photos; days
  that show messages and photos together.
- Obsidian vaults (Stage 1.5).
- For qfoto, later: writing metadata and deleting from the gallery; the other pages of a multi-page TIFF;
  the page noticing new photos by itself; sharing it on the home network.
- For qvideo, later: sharing it on the home network; playlists that reach over several vaults; films and series, which it leaves out on purpose.
- For qaudio, later: changing tags; playlists that
  reach over several vaults; cutting a file that holds several episodes; playing on other devices at home.
- **Person page redesign**: the calendar at the top is a stopgap (Phase 1.5, `20261123-02`).
- Further message sources: Slack, Telegram, Google Chat (Phase 1).
- Stage 2: the search index, the personal model and the heirs' "Ask" experience.
- Stage 3: presentation mode (read-only, its own port) and a Docker image; Phase 1 laid the ground
  (`caixa worker --read-only`).
- Live mail accounts (IMAP, the Gmail API) and other mail formats (Maildir, PST, folders of `.eml`)
  were out of scope for Phase 1.5.

### Improvements carried forward

- From Phase 1.5 - PDF:
  - Apple Intelligence's guided generation (a JSON schema) and Apple's `NLContextualEmbedding` in
    the Swift helper;
  - whether Ghostscript is needed;
  - documents for box people who have no messages, and so no person page (with the person page
    redesign);
  - search across mail and messages, using the same `chunks` table (Stage 2);
  - `chattr serve` should flush the link it prints, so its test needs no `PYTHONUNBUFFERED`.

- **Names from the To line**: mail the owner sent to someone who never wrote back is filed under
  their address, though the To line names them (Phase 1.5, `20261123-05`).
- **Before Update, only categories show at once**: a merge or a new name appears on the people page
  after **Update the pages**; it could be shown at once, as categories are (`20261123-11`).
- **Redraws on very large boxes**: a full update still builds every page's data to see which
  changed, each worker loads the whole archive, and a people-page-only update loads it once. A
  record of which pages each change touches would let an update build only those (`-09`, `-11`).
- **Live updates instead of polling**: the people page asks for the job list every 0.7 s while busy;
  the service already sends events (`/api/caixa/events`) that could drive the bar.
- **Safari in the browser tests**: only Chromium runs here; WebKit would catch drag-and-drop
  differences (`20261123-03`).
- **Typing and lint**: `mypy` stops on a numpy stub in the development environment and keeps four
  older notes in `caixa/apple_intelligence.py`, `translation.py` and `summaries.py`; the project has
  no `ruff` configuration of its own, so its default rules flag older code.
- **A person named "Removed"** would share the `People/Removed/` folder name with the kept mail of
  removed people (their own page stays separate).
- **Signature images**: the size under which a repeated inline image counts as a signature is still
  to be set from real mail (Phase 1.5 open question).
- **Undo after Reduce** leaves the reduced mails only in the source they were reduced from (known,
  explained in the dialog).

### To confirm with the maintainer (from Phase 1)

- The Google Voice forwarded-copy rule (ten minutes, exact words): keep or remove once a full Google
  Voice import shows whether it finds any.
- Choices marked "NEEDS MAINTAINER CONFIRMATION" in Phase 1's tickets: `.caixa/owner.json` as the
  preference file; the open-page button in Unassigned; one reused window for box pages; "Sent,
  recipient not recorded" for iMessages that name nobody; the sign-in link valid until Caixa stops;
  original HEIC/PNG not kept beside the JPEG; voicemail audio at 16 kbit/s; three undo snapshots.
- Real-data trials still to do: WhatsApp, Instagram, a vCard, faster-whisper, Windows, and the
  mirrors of Chattr, qfoto and qaudio (they need the `CHATTR_MIRROR_TOKEN`, `QFOTO_MIRROR_TOKEN` and `QAUDIO_MIRROR_TOKEN` secrets and run on
  every push to `main`).

## Next

**Finish InterfaceUpdates.** The maintainer reads this documentation and the completion report and
tries the pages on the real box (and Safari from disk); then the project is merged into `working`
and released with Phase 1.5 - PDF. After that, the backlog above: handles recorded as found names,
photos, video, audio and notes as sources the pages already know how to show, and the personal model.

**Try Social on real exports.** The maintainer imports their Facebook and Instagram archives (the
completion report's testing guide says what to look at, Safari first); what differs from the guide
the readers were built on becomes a ticket. Then `2026-Istanbul/Social` is merged into `working`, and
Twitter/X joins as one more reader and importer.
