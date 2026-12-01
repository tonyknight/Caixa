# Caixa

> *Caixa*: Portuguese for **box**.

A generation ago, a person's life survived as physical things: photo albums, letters, tapes,
paper records. Whoever inherited them could pick them up and understand them. Today a life is
born digital. It lives in phones, cloud accounts and messaging apps, and it can vanish with a
lost device, a closed account, or a death nobody planned for. Even carefully exported data
becomes a pile that the next generation has to dig through to understand their own family
history.

**Caixa is an open-source digital-legacy system.** It turns a person's scattered digital life
into one durable box that their family can actually use: files they can read in any web browser
today and in decades, a way to ask questions of them, and nothing that depends on a company, a
cloud account or even on Caixa itself.

- [How Caixa works](#how-caixa-works)
- [How we think about it](#how-we-think-about-it)
- [Part 1: Collectors](#part-1-collectors) · [Part 2: A personal model](#part-2-a-personal-model) ·
  [Part 3: The harness](#part-3-the-harness)
- [Where the project is](#where-the-project-is)
- [Installation](#installation) · [Using Caixa from the command line](#using-caixa-from-the-command-line) ·
  [The browser interface](#the-browser-interface)

## How Caixa works

```
 your exports ──► COLLECTORS ──► THE BOX ──► PERSONAL MODEL ──► HARNESS
 (WhatsApp, iMessage,  transform and   durable files    answers from the     runs all of it in a
  mail, voicemail …)   organize them   + databases      box, citing it       web browser, locally
                                                         (planned)
```

1. **Collectors** transform personal data into an archival form. Most data arrives as
   takeout-style exports (Google, Facebook/Instagram, WhatsApp, Apple and others), organized for
   each platform's database rather than for people. Collectors rename, date, fix and organize
   that data, **dates first, people second**.
2. **The box** is where the result lives: a folder of ordinary files (pages, photos, recordings)
   with a database beside it that keeps everything findable and connected. Its pages open in any
   browser straight from the folder, and the same pages show their tools when Caixa is running
   (see [The box's pages](#the-boxs-pages)).
3. **A personal model** is a small, open, local AI that becomes the expert on that person. It
   answers from the box and cites the original messages, photos and documents. *(Planned.)*
4. **A harness** runs the whole thing on your own computer, in a web browser, so a person can
   build their box, and someone who inherits it can read, browse and ask, with no technical
   knowledge. It is built to be updated for years without touching the data.

## How we think about it

**Normalize for people, not platforms.** An export is organized for a platform's database: opaque
file names, dates kept in side files, times as UTC counters, text encoded twice, one enormous file
per conversation. Caixa transforms a *copy* into something a person can use: files renamed with
their dates, dates written into the files' own metadata (when ExifTool is installed), text repaired, times kept with their
local offset, everything grouped by person and by date. Your original exports (and anything a
live app still uses) are never changed.

**Dates first, people second.** Dates are the backbone: every transformed file is named
`(YYYY-MM-DD) name.ext`, with honest precision (`(2019-07) …` or `(2019) …` when only the month or
year is known; a day is never invented). People are the second axis: all of your messages with one
person, across every app, live together in one place.

**Local first.** Nothing leaves your computer unless you say so. There is no cloud service in the path;
speech-to-text runs on your own machine, and translation, when you turn it on, talks only to the address
you give. A paid translation service on the internet needs a second, explicit yes.

**Open, durable formats, and Caixa is an enabler, not a requirement.** The box is SQLite, HTML,
JSON and standard image metadata. Everything at its top level is ordinary files you can open with a
web browser or a file manager, with or without Caixa. Chattr, the message converter at the heart of
Phase 1, runs on its own without Caixa installed.

**Import again, safely.** Every item gets a stable identity, so importing a newer export that
overlaps an older one adds only what is new and changes nothing else. Every change is recorded in an
append-only log. That is what keeps a box current for years, and what lets later stages (search,
the model) catch up incrementally instead of starting over.

**Facts come from records, not from memory.** When a model answers a question about a person's life, the
facts must come from the box and be cited, never from what the model "remembers" (more in
[Part 2](#part-2-a-personal-model)).

## Part 1: Collectors

A **collector** is how one kind of export enters a box. Each one declares what it accepts, the plain
steps to export from that platform, and an options schema; it can **preview** an import (a dry run: counts,
date range, people, what is not yet named) and **run** it, reporting progress. The command line and the
browser are built from those declarations, so **a new collector appears in both with no interface
work**. Collectors are found through a Python entry-point group (`caixa.collectors`), so a new source can
ship as its own package.

Phase 1 delivers the **messages** collectors. **[Chattr](tools/chattr/)**, an existing open tool, is
carried into Caixa as the converter for every conversation-like source:

| Source | Takes | Notable details |
| --- | --- | --- |
| iMessage | the macOS `chat.db` | read-only, tapbacks, spam tagged (never dropped) |
| WhatsApp | an exported chat (`.zip` or folder) | media filed with the person, ambiguous dates resolved |
| Facebook Messenger / Instagram | "Download your information" JSON | doubled text encoding repaired |
| Mail | `.mbox` (a Gmail Takeout, Apple Mail, …), zipped or not | never imported whole: read, cleaned of junk, sorted by sender, and only the chosen conversations imported; the rest left in a smaller mbox |
| Google Voice | a Takeout folder | calls, texts and voicemail audio |
| iPhone voicemail | a backup's voicemail folder | optional transcription on your own computer |

What happens to an export: it is **read** into a common shape (conversations, people, messages,
attachments, reactions); its **attachments are filed** under dated names next to the person; messages are
**stored under stable IDs**; handles (phone numbers, addresses, usernames) are **matched to people**;
**pages are drawn**, one per person and year; and the **master database** is updated to say which page
shows each item. How each step works, and what happens to attachments in particular, is described in
[`docs/Documentation/Collector.md`](docs/Documentation/Collector.md). How Caixa names the files it
files in a box (`(DATE) Title - Author.ext`) is set out in
[`docs/Archival names.md`](docs/Archival%20names.md).

**PDF documents** (Phase 1.5 - PDF) have their own collector, `pdf`. It takes a PDF, a folder
of them or a zip, and never changes the originals. Each file is:

1. hashed, and skipped if the box already has it;
2. inspected page by page;
3. given an invisible text layer on its scanned pages, on your own computer (OCRmyPDF and
   Tesseract), and checked against the original before that copy is kept;
4. filed as `Documents/PDF/<year>/<author>/(date) Title - Author.pdf`.

A model on your computer (Apple Intelligence, or an endpoint such as LM Studio) reads each document
to say what it is, who issued it and when. Every answer is checked against the pages. Only a
confident one renames and files the document; the rest wait for you, and a document whose author or
date can't be worked out waits in `Documents/PDF/Unrecognized/`. Each year and author has a page of
cards, and each card opens its PDF over the page.

Served by `caixa serve`, the documents can be searched by their words (scans too) and by meaning,
corrected, tagged, and asked questions: the model answers from the pages it is given and cites
document and page, and an answer citing anything else is refused. Authors and people named who are
people of the box show the documents on their person pages. See
[PDF documents](docs/Documentation/Collector.md#pdf-documents).

**Two databases, on purpose.** Chattr keeps its own working store (`chattr.sqlite`), so it can run
standalone and iterate quickly. Caixa's **master database** (`caixa.sqlite`) is the source of truth: one
row per item (a message, a mail, a call, a voicemail), the people, their names, a record of every
import, and the append-only change log. The master sees every kind of data and resolves identities
across all of them, which no single collector can. Collectors hand over to it through a read-only
attachment of their own database, never by writing into each other.

**What a box looks like today:**

```
<Box name>/
  README.md        plain language: what this folder is
  index.html       start here: every person
  People/          <Person>/<Person>.html (everything, one page), <Source>/Attachments/(date) time sender.ext,
                   Mail/<Account>/(date) subject.html (a page per conversation) + Attachments/
  Groups/          <Group>/  the same, for group conversations
  Documents/       PDF/PDF.html (every document), PDF/<year>/<author>/(date) Title - Author.pdf and
                   <author>.html (its cards), PDF/Unrecognized/ (what waits for an author or a date)
  Inbox/           drop exports here
  .caixa/          Caixa's own working files: the databases, logs, working copies
```

Photos and video will be their own domain with their own tool: a later project.

## Part 2: A personal model

*This part is planned, not built. Phase 1 builds the foundation it stands on.*

The idea: a small, open AI model that runs on your own computer and becomes the **expert on one person**,
able to answer "what did Grandma say about the move to Lisbon?" the way a good archivist would: from the
records, with the sources shown.

**The decision that shapes everything: facts are retrieved and cited, never stored in the model's
weights.** A fact held in weights has no provenance, blurs similar events together, cannot say "the
record is silent on that", cannot be corrected cleanly, and can leak private data. So the model looks
things up in the box and cites the records it used, and the design follows from that:

- **Training is for skill, not for facts.** What the model learns is how to use *this* box: how to query
  its schema, to cite record IDs, to decline when the record does not say, and who the cast of characters
  is. The method is retrieval-augmented fine-tuning on question-and-answer examples generated from the
  database itself, with sealed and private items left out.
- **Citations are checked.** A deterministic verifier checks every citation the model gives against the
  database. An answer that cites something that is not there does not pass.
- **It stays current without starting over.** Each stage of the pipeline remembers the last change number
  it processed in the master's change log. Conversations are cut into sessions, a mail is one chunk, a call
  or voicemail transcript is one chunk; summaries are recomputed only where new items arrived; adapters are
  retrained now and then, gated by an evaluation.
- **It speaks as an archivist, with citations.** A first-person persona exists only if the person it is
  about turned it on.

**What Phase 1 already does for it:** stable IDs for every item and links from every item to every person
involved; an append-only change log to catch up from; a privacy level on every item; transcripts and
translations kept beside the original text, never instead of it; and local-only speech-to-text and
translation. The design reserves places in the box for the later search index and knowledge stores.

## Part 3: The harness

Most people who will use a box are not technical: the person building it, and above all the family who
inherits it years later. The interface has to be a **web browser**, ask as little of the computer as
possible, and keep working for years while its parts change.

**Caixa's own window.** `caixa serve` starts one Python process that holds the data code and a
small web server, and opens the browser on it. Nothing else needs to be installed or running.

```
 browser ──► caixa serve (Python, 127.0.0.1 only) ──► service layer ──► collectors, master database, box
           sign-in link, session cookie,            the same calls the command line and
           Host and Origin checks                   `caixa worker` use
```

The window is the Caixa page: create or open a box, then Import, Jobs, People, Browse and Settings,
in the Nord colours the box's own pages use. The box's pages are served at their own addresses
(`/box/…`), so their links work unchanged, and they open in a window of their own beside Caixa's,
where the index page's sorting, naming and removing have the whole screen. Caixa used to run inside
DeepSeek Harness; that proved a poor fit for collecting and editing, and the window is now Caixa's
own (see the Phase 1 Requirements, amendment of 2026-11-17). Its code is in [`web/`](web/).

**Platform independent.** There is no native app. The interface is a browser page served from your own
computer (`127.0.0.1` only), so it looks and behaves the same wherever Python runs: developed and
tested on Linux, with macOS as the target (it has to be, for iMessage), and other systems to follow. The
box itself is a folder: copy it to a drive, a NAS or a USB stick and it is still complete. A Docker image
is planned.

**Built to be updated.** Four decisions keep the interface replaceable and the data safe:

- **The worker's protocol is the seam.** The command line and the browser both go through one service
  layer, and the browser reaches it only through a small, documented JSON-RPC protocol. The interface can
  be rebuilt or upgraded without touching the data code, and the data code without touching the interface.
- **The window comes built.** Its code (React, in `web/src`) is built into the Python package
  (`caixa/data/web/`) and committed, so running Caixa needs no Node.js. Only someone changing the
  interface builds it, and a test fails if the sources change without a rebuild.
- **New sources need no interface work.** A collector installed as a package appears in the import wizard
  with its form and its "how to export" card.
- **Updating a box is just importing.** Importing a newer export adds only what is new, and the pages are
  redrawn; there is no "upgrade the archive" step.

**Privacy of the window.** It listens on this computer only; the sign-in link carries a secret
ticket, shown only in the terminal (and in Caixa's own folder, readable only by you); requests are not
logged. A read-only mode (`caixa worker --read-only`) already exists as the groundwork for a
**presentation mode**: a box opened for reading, on a port of its own, in which nothing can be changed.

## Where the project is

Caixa is in early development; version 0.5.0 closed its first project (Phase 1, the collectors), and version 0.5.1 its second (Phase 1.5, mail without the noise, 2026-11-24). PDF documents (2026-11-30) and the box's new pages (InterfaceUpdates, 2026-12-01) followed. This is what exists today, and what does not. The story so far, the issues met along the way and the backlog are in [`Development.md`](Development.md).

| | Status |
| --- | --- |
| **Message collectors** (iMessage, WhatsApp, Messenger/Instagram, mail, Google Voice, voicemail) | Built and tested against synthetic exports in every format; iMessage, Messenger, Google Voice, iPhone voicemail and mail also tried by the maintainer on real exports |
| **Mail without the noise** (Phase 1.5): read an mbox, Clean mail, Sort mail, import the chosen conversations, summaries (Apple Intelligence first), the Reduced mbox; changes on the people page drawn together with **Update the pages** | Built, tested on a synthetic noisy mailbox and in a real browser, and used by the maintainer on real mailboxes in a box of 48,000 pages |
| **The box's pages** (InterfaceUpdates): a dashboard as the box's home, one sidebar on every page (Caixa, Identities, Collections), identities as people, businesses and organizations each with a page of their own, Names to match, find, and every list as data in pieces, so a page stays small at 400,000 items and 5,000 identities; from disk, and through `caixa serve` with its tools | Built, tested in a real browser from disk, served, read-only and with scripts off; to be tried by the maintainer in Safari and on real boxes |
| **PDF documents** (Phase 1.5 - PDF): import, OCR of scans, validation, archival names by year and author, reading by a local model with checked evidence, review and corrections, tags, search by words and by meaning, Ask with checked citations, documents on person pages | Built, tested on a synthetic family of PDFs and in a real browser; to be tried by the maintainer on a Mac with real documents |
| **The box and the master database** | Built |
| **Command line** (`caixa`, and Chattr's own `chattr-cli`) | Built |
| **Browser interface**: create a box, import wizard, jobs, people, browse, settings, Clean mail and Sort mail | Built, and tested in a real browser against the real `caixa serve` |
| **Chattr's own browser page** (`chattr-cli serve`) | Built |
| **Search index and Ask** for documents | Built (full text and meaning, for PDFs) |
| **Search across every kind of item, personal model, the heirs' "Ask" experience** | Planned |
| **Presentation mode** (read-only, its own port), **Docker image** | Planned (a read-only service exists) |
| **More sources** (Slack, Telegram, Google Chat, photos, other document formats) | Planned |
| **Windows** | Untested |

The known gaps of the collectors (for example, that iMessage attachments still in iCloud cannot be
fetched) are listed in [`docs/Documentation/Collector.md`](docs/Documentation/Collector.md#known-limitations).
Each project's briefing, requirements and ticket history are in
[`docs/ai/Istanbul/Phase1-Collector/`](docs/ai/Istanbul/Phase1-Collector/) and
[`docs/ai/Istanbul/Phase 1.5 - Mbox/`](docs/ai/Istanbul/Phase%201.5%20-%20Mbox/),
[`docs/ai/Istanbul/Phase 1.5 - PDF/`](docs/ai/Istanbul/Phase%201.5%20-%20PDF/) and
[`docs/ai/Istanbul/InterfaceUpdates/`](docs/ai/Istanbul/InterfaceUpdates/).

## Installation

Caixa runs on your own computer; nothing is sent anywhere. It is developed and tested on Linux, and
macOS is the target for iMessage. Windows is untested (and `caixa serve` does not support it yet).

### What you need

| You need | For | Notes |
| --- | --- | --- |
| **Python 3.10 or newer** | everything | Required. Chattr's Python packages (Jinja2, vobject, phonenumbers, tqdm, python-dotenv, Pillow, pillow-heif, ffmpeg-python) are installed with it; that is the only time the network is needed. |
| **Disk space** | every import | A box keeps its own copy of photos and recordings (your exports are never changed), so allow at least the size of the exports you import, and more for a large iMessage library. |
| **ExifTool** | optional, recommended | Reads the date a photo was really taken, and writes the message date into photos that have none. Without it photos are dated by the message that carried them and nothing is written into them. Install with your package manager (`brew install exiftool`, `apt install libimage-exiftool-perl`). |
| **FFmpeg** | recommended | Files recordings (voicemail, voice notes) as `.m4a`, which every browser plays; without it they are kept in their original format. Also prepares audio for local speech-to-text. |
| **A local speech model** | optional | To transcribe voicemail: whisper.cpp's `whisper-cli` and a model file, or the `faster-whisper` package and a model folder. Caixa never downloads a model. |
| **A translation model** | optional | Any OpenAI-compatible service: one on your own computer (for example Ollama at `http://localhost:11434/v1`) or a paid one (OpenRouter, DeepSeek) with your API key. Off until you turn it on; set it up and test it in Settings. |
| **PyMuPDF** | PDF documents | Installed with Caixa. It is licensed under the AGPL-3.0 (see [`NOTICE`](NOTICE)). |
| **OCRmyPDF, Tesseract and Ghostscript** | optional, for scanned PDFs | Give scanned pages a searchable text layer. Install with `pip install -e ".[ocr]"` plus your package manager (`brew install ocrmypdf` on a Mac brings all three; `apt install tesseract-ocr ghostscript`). Install each language you need (for Portuguese, `tesseract-ocr-por`) and set them in Settings, Documents. `caixa doctor` says what is found. Without them, scans are kept and wait for OCR. |
| **A local model for documents** | optional | The summaries' model (Apple Intelligence on a Mac, or an OpenAI-compatible endpoint on your computer such as LM Studio) reads documents and answers questions about them. Documents are never sent to a service on the internet. Without it, documents are filed by what their file names and properties say. |
| **An embedding model** | optional | For search by meaning: an embedding model the same endpoint serves, named in Settings, Documents. |
| **macOS "Full Disk Access"** | iMessage only | macOS lets a program read `~/Library/Messages/chat.db` only after you allow it in System Settings, Privacy & Security. Caixa opens the database read-only. |

The command-line collectors need only Python. Everything in the table marked optional can be added
later.

### Install

From a checkout of this repository, the install script does everything in one go:

```bash
git clone https://github.com/tonyknight/Caixa.git
cd Caixa
./tools/install.sh
source .venv/bin/activate
```

It installs ExifTool, FFmpeg, and OCRmyPDF with Tesseract and Ghostscript, using Homebrew on a Mac
or apt on Debian and Ubuntu; on other systems it says what to install. It then makes `.venv`,
installs Chattr and then Caixa into it, and ends with `caixa doctor`. Running it again is safe.

Its options:

- `--languages "eng por"`: Tesseract's languages for scanned PDFs (English alone by default);
- `--dev`: also the test tools and the window's Node packages;
- `--no-system`: Python only;
- `--dry-run`: show the steps and do nothing.

`./tools/install.sh --help` lists every option.

By hand, the Python part is:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e tools/chattr -e ".[ocr]"
```

Both packages go in one command, **Chattr first**: Caixa depends on Chattr by name, and an
unrelated project of that name exists on PyPI, so Chattr must come from `tools/chattr`. This also
installs `chattr-cli`, Chattr's own command, which works without Caixa.

Check it worked:

```bash
caixa --version         # caixa 0.5.1
caixa collectors        # lists the collectors (iMessage, WhatsApp, Messenger, mail, Google Voice, voicemail, PDF documents)
```

Then start the browser interface:

```bash
caixa serve --box ~/Our\ Box
```

Settings shows which version and commit of Caixa is running. A running Caixa keeps the code it
started with: after an update, stop it and start it again (Settings and `caixa serve` both say so when
the code on disk is newer than what is running).

## Using Caixa from the command line

Everything the browser interface does is also a command, and gives the same result:

```bash
caixa box create ~/Our\ Box --name "Our box" --owner "Your Name"
caixa collectors whatsapp                      # how to export from WhatsApp, and its options
caixa import whatsapp ~/Downloads/chat.zip --box ~/Our\ Box --preview
caixa import whatsapp ~/Downloads/chat.zip --box ~/Our\ Box
caixa people unresolved --box ~/Our\ Box        # numbers and names no one is called yet
caixa people link WhatsApp "Ana Costa" "Ana" --box ~/Our\ Box
caixa mail read ~/Downloads/takeout.zip --account Gmail --box ~/Our\ Box   # mail: read, then
caixa mail clean ~/Downloads/takeout.zip --write --box ~/Our\ Box         #   clean,
caixa mail senders "(2026-11-20) All mail [Cleaned].mbox" --box ~/Our\ Box  #   sort,
caixa mail import "(2026-11-20) All mail [Cleaned].mbox" --box ~/Our\ Box   #   import,
caixa mail reduce "(2026-11-20) All mail [Cleaned].mbox" --box ~/Our\ Box   #   and keep the rest
caixa import pdf ~/Downloads/Statements --box ~/Our\ Box     # PDFs: a file, a folder or a zip
caixa documents review --box ~/Our\ Box                       # what waits for you, and why
caixa documents update ID --author "Águas do Vale" --date 2024-03 --box ~/Our\ Box
caixa documents search "água 2024" --box ~/Our\ Box
caixa documents ask "How much was the March water bill?" --box ~/Our\ Box
```

Set `CAIXA_BOX` (or run inside the box) to leave out `--box`. Drop exports into the box's `Inbox/`
folder if you prefer; it is listed in the interface.

`caixa worker [--box PATH] [--read-only]` serves the same operations over standard input and
output as JSON-RPC 2.0, one JSON object per line. That is how the browser interface talks to
Python; it is not a network service. Its methods (`box.*`, `collectors.list`, `import.*`,
`jobs.*`, `mail.*`, `documents.*`, `people.*`, `browse.*`, `files.list`, `inbox.list`, `settings.*`), notifications
(`job.progress`, `job.finished`, `inbox.changed`) and error codes are described at the top of
[`caixa/worker.py`](caixa/worker.py). With `--read-only`, every method that would change the box is
refused, and nothing is written.

## The browser interface

```bash
caixa serve --box ~/Our\ Box     # starts Caixa and opens your browser
caixa serve --no-browser         # prints the link instead
caixa serve --stop               # stops it (from any terminal; Control-C works too)
```

`caixa serve` listens on `127.0.0.1` only, on any free port unless you give `--port`. It opens the
browser with a sign-in link; a browser without it sees only a page saying to use the link. Run
`caixa serve` again while it runs and it opens the same window instead of starting another; it
remembers what is running in its own folder (`~/.local/share/caixa`, or `~/Library/Application
Support/Caixa` on a Mac). Progress of each import is shown in the terminal as it goes.

The window's code is in [`web/src`](web/src) (React). After changing it, rebuild it with
Node.js 24.9 or newer (only to change the window; running Caixa never needs it):

```bash
pnpm --dir web install           # once
pnpm --dir web run build         # writes caixa/data/web/, which is committed
```

**Picking up where you left off.** Caixa remembers the box you had open, the section you were in and
an import you had set up but not started, in its own folder (never inside a box). Stop it and start it
again and you land where you were; `caixa serve` reopens your last box (or pass `--box`).
**When something does not work**, an import that finds nothing now says what it saw and what it
wanted, and `caixa doctor` (or **Create a report** in the browser) makes a report you can paste, with
no names, numbers or messages in it. Details are in
[`docs/Documentation/Collector.md`](docs/Documentation/Collector.md#when-something-does-not-work).

## The box's pages

A box is read in a web browser, from its own folder, by anyone: **open `index.html`**. It needs no
internet and nothing running. With Caixa running (`caixa serve`), the same pages show their tools.

- **The dashboard** (`index.html`) is the box's home: what it holds (items, identities, its size on
  disk, its years), the years by source, one card per collection (the same size, whatever it holds;
  dashed for a source not imported yet), identities by category and kind, what needs you, and the
  last imports. It never lists people or messages, so it stays small however large the box grows.
- **One sidebar on every page**: **Caixa** (All, Unrecognized, Names to match, Unassigned),
  **Identities** (Family, Friends, Business, Acquaintances, and their subcategories) and
  **Collections** (Group Texts, Mail by account, Documents ▸ PDF; Photos, Video, Audio and Notes
  are shown as not yet). Its counts are the same everywhere. A **find** box finds names, other
  names, titles and tags.
- **Identities** are people, businesses and organizations. `People/People.html` shows them as
  tiles, in views for All, Unrecognized, Unassigned and each category, with a filter, kinds, a sort
  and a letter rail. Each has a page, `People/<Name>/<Name>.html`: years and sources to combine,
  a calendar of the weeks (a week jumps to its entries), the people and groups in common, and
  every entry from them or about them, by year. A document's author is an identity, and so is a
  person a file name names (`[Ana Costa]`).
- **Names to match** lists the names imports found that could be identities (documents' authors,
  tags in file names), with each one's best match and why.
- **Every list is data in pieces**, beside its page in a hidden `.data/` folder (at most 2 MB a
  piece), loaded by script tags from disk and fetched when served. Only the pieces needed load:
  the identity page's years, find's first letter.

**Served**, the pages also let you sort identities (select with ⌘ or Shift, or draw a box; drag them
onto a category; merge one into another by dropping it there), make subcategories, rename, set the
kind, name handles, match names, and search inside documents. Changes wait for **Update the
pages**, and wait too while Caixa is working, with a bar saying what it is doing. `caixa serve
--read-only` shows the pages with no tools. With scripts off, every link still works and each list
shows its first page.

A box made before these pages is redrawn as them the first time it is opened. Only the pages Caixa
itself wrote are replaced. How a new source joins the pages (the section contract) is in
[`docs/Documentation/Collector.md`](docs/Documentation/Collector.md#adding-a-source-the-section-contract).

## Chattr and its mirror

Chattr lives in `tools/chattr/` and is mirrored to its own repository by
`.github/workflows/mirror-chattr.yml` (a fast-forward of `git subtree split`, never forced). The
workflow needs a write token for Chattr's repository, stored as the repository secret
`CHATTR_MIRROR_TOKEN`. The maintainer creates it once; the steps are in
[`tools/mirror/README.md`](tools/mirror/README.md).

## Contributing

Work is organized into release trains and projects with
[Bora](https://github.com/tonyknight/Bora). Start with [`AGENTS.md`](AGENTS.md) and the
project's briefing and requirements. Tests use synthetic data only: never commit real personal
data.

## License

Caixa is free software, licensed under the **GNU General Public License, version 3 or later
(GPL-3.0-or-later)**. See [`LICENSE`](LICENSE) for the full text and [`NOTICE`](NOTICE) for
copyright and included components.
