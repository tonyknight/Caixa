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
   with a database beside it that keeps everything findable and connected.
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
| Facebook and Instagram **posts** | "Download your information" JSON (the same export) | only your own photo and video posts, albums and stories; each picture filed once under `Social/`, with its date and place written inside; friends and tags matched to identities |
| **Photos and videos** | a folder, with every folder inside it | photos are copied into `Photos/` under the date each was taken (or moved, when asked), with a gallery that opens without Caixa; the work of **[qfoto](tools/qfoto/)**, an open tool of its own that comes with Caixa. Videos in the folder go to the home videos, in `Video/` |
| **Music and spoken word** | a folder of audio, a [qaudio](tools/qaudio/) vault, or a folder with several | a vault comes in whole, by its name and its type, with its playlists, stars, plays, texts and pictures; any other folder becomes a vault, or adds to one; with a player that opens without Caixa; the work of **[qaudio](tools/qaudio/)**, an open tool of its own that comes with Caixa |
| **Music videos and home videos** | a folder of videos, a [qvideo](tools/qvideo/) vault, or a folder with several | a vault comes in whole, by its name and its purpose; any other folder becomes a vault, or adds to one; music videos are filed by artist and home videos by year, each under the name it has; with a page that opens without Caixa; the work of **[qvideo](tools/qvideo/)**, an open tool of its own that comes with Caixa |
| **Notes** | an [Obsidian](https://obsidian.md) vault, as a folder or a Git repository | its Markdown files as they are, and nothing else; from a repository with their whole history, and kept in step with it: what is removed or moved there is removed or moved here; with a reader that opens without Caixa |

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

A library you have named well (`(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf`) is the preferred
way to bring in many PDFs: the name is the truth, no OCR or model touches the file, and each original is
deleted once it is filed. What is left is what was never named. The **Maintenance** tab (and `caixa library`) has
two jobs. **Name leftover PDFs**: point it at the folder, press *Look for names*, and Caixa proposes a name for each
leftover from its name, the dates and names written inside it, the PDF's own properties and, if you set one, a model on
this computer; you see what was found in three groups with the evidence, tick the ones you trust, and *Rename and
import* does both in one step (renaming in place never overwrites another file); what is left is shown, and you name
those by hand and look again. **Improve PDFs already in Caixa**: see by identity who needs OCR, a summary or search by
meaning, with the time for your Workers setting, and run it for the identities you choose; summaries are tried on up
to 100 documents first and kept only when you like them. Neither changes a document's name, date, author, tags or
folder.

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
  Photos/          index.html (the gallery), <year>/<month>/(date) time.jpg, Undated/
  Audio/           index.html (the player), and a folder for each vault: Music/<Artist>/<year> <Album>/01 <Title>.mp3
  Video/           index.html (the page), and a folder for each vault: Home Videos/<year>/(date) time [Tag].mp4
  Obsidian/        index.html (the reader), and a folder for each vault, with its notes as they are
  Inbox/           drop exports here
  .caixa/          Caixa's own working files: the databases, logs, working copies
```

**Photos are their own domain, with their own tool: [qfoto](tools/qfoto/).** It files them by
date into one folder, reads everything their metadata says (captions, people and their faces, nested
tags, events, places) into a readable database, and draws a gallery with smart albums and a map that
opens from the folder with nothing running. It works on its own today, without Caixa, and is under the
MIT License, so that anyone can use it for their photos alone. In a box, the people tagged in photos are the
box's identities: one page holds someone's messages, documents and photos, with their face on it, and leads to
the gallery and back.

**Music and spoken word are a domain of their own too, with their own tool: [qaudio](tools/qaudio/).** It keeps them in
**vaults**, each with a name and a type (music, spoken word, or one you describe), reads what their tags say, looks up
texts and pictures about the artists, and draws a player that opens from the folder. It works on its own, without Caixa, and is
under the MIT License. A box holds any number of vaults, side by side in one player. Artists, albums and songs are
found from the box's find box and never become identities: a singer is not someone this person knew.

**Video is one more, with [qvideo](tools/qvideo/).** It keeps videos in vaults too, of two kinds. **Music videos** are grouped by artist, as
songs are, and nobody in them becomes an identity. **Home videos** are in order by year and day, and the names in their
brackets, `(2023-07-04) 18-30-05 [Ana Silva].mp4`, are who is in them: identities of the box, as in photos. Every file stays as it is and
keeps its name, and one page plays them all, opened from the folder. It works on its own, without Caixa, and is under the MIT License.

**Notes come from Obsidian, and need no tool of their own:** Obsidian is that tool. A vault's Markdown files come into the box as they are, and nothing is
ever written to the vault. If it is a **Git repository**, notes go on being written and committed there, and *Update* brings the box in step: new and changed notes,
removed ones, moved folders, and the history, which can be read day by day. Any other vault is imported, and is read only. The reader follows links both ways, finds
titles, words, tags and days, and draws formulas and diagrams, with nothing running. A link to someone the box knows, `[[Ana Silva]]`, brings
the note to their page.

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
           Host and Origin checks,                  the same calls the command line and
           no other site answered                   `caixa worker` use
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

**Privacy of the window.** It listens on this computer only, answers only requests that name its own
address, and does not answer a page of another site; there is no sign-in, so its address opens in any
browser on this computer. Requests are not logged. A read-only mode (`caixa worker --read-only`) already exists as the groundwork for a
**presentation mode**: a box opened for reading, on a port of its own, in which nothing can be changed.

## Where the project is

Caixa is in early development; version 0.5.0 closed its first project (Phase 1, the collectors), and version 0.5.1 its second (Phase 1.5, mail without the noise, 2026-11-24). This is what exists today, and what does not. The story so far, the issues met along the way and the backlog are in [`Development.md`](Development.md).

| | Status |
| --- | --- |
| **Message collectors** (iMessage, WhatsApp, Messenger/Instagram, mail, Google Voice, voicemail) | Built and tested against synthetic exports in every format; iMessage, Messenger, Google Voice, iPhone voicemail and mail also tried by the maintainer on real exports |
| **Mail without the noise** (Phase 1.5): read an mbox, Clean mail, Sort mail, import the chosen conversations, summaries (Apple Intelligence first), the Reduced mbox; changes on the people page drawn together with **Update the pages** | Built, tested on a synthetic noisy mailbox and in a real browser, and used by the maintainer on real mailboxes in a box of 48,000 pages |
| **PDF documents** (Phase 1.5 - PDF): import, OCR of scans, validation, archival names by year and author, reading by a local model with checked evidence, review and corrections, tags, search by words and by meaning, Ask with checked citations, documents on person pages | Built, tested on a synthetic family of PDFs and in a real browser; to be tried by the maintainer on a Mac with real documents |
| **PDF maintenance** (Istanbul/PDF-Maintenance): a Maintenance tab with two jobs: name leftover PDFs (look for names, review in groups with evidence, rename and import in one step) and improve the PDFs already in Caixa (OCR, summaries tried before kept, search by meaning, by identity, with every worker) | Built, tested on synthetic PDFs and in a real browser; to be tried by the maintainer on a copy of the real library |
| **Social posts** (Istanbul/Social): Facebook and Instagram exports, only the owner's own photo and video posts, albums and stories (no statuses, link-shares, reshares, comments or likes); each picture filed once by its post's date with the date and place inside; friends, followers and tags matched to identities; a Social section in the left bar with each platform's dashboard, Posts, Photos by album, Videos and Friends or Followers; posts in the find box and on identity pages | Built, tested on synthetic exports shaped as the maintainer's export guide describes, and in a real browser from disk, served and read-only; to be tried by the maintainer on real exports and in Safari |
| **Photos and video** (Istanbul/Phase1.5/qfoto): [qfoto](tools/qfoto/), a tool of its own: import, scan and rebuild; HEIC, RAW and TIFF as JPEG; all of the standard metadata; a gallery from the folder or served, with search, smart albums, albums and a map; links, faces and Python calls for other programs | Built, tested on made-up photos and at 200,000 of them in a real browser; to be tried by the maintainer on real photos, and in Safari and Firefox |
| **Music and spoken word** (Istanbul/Phase1QAudio): [qaudio](tools/qaudio/), a tool of its own: import, or use a folder where it lies; vaults for music and for radio shows; a player from the folder or served, artist or show first, with search, a queue and JSON playlists; texts and pictures looked up into Markdown; Apple Music's history | Built, tested on made-up sounds and at 100,000 songs in a real browser; used by the maintainer on real music with the real sources; to be tried on real radio shows, and in Safari and Firefox |
| **Audio in the box** (Istanbul/Phase1-QaudioIntegration): import whole vaults, several at once, or a plain folder, by copy or by move, and undo; each vault in the left bar and on the dashboard by its name and type; every artist, album, song and show in the find box; the player from the folder, served and read-only, with stars, playlists and texts kept; scan, rebuild and look up from Settings, looking up beside the other jobs; a box of audio alone | Built, tested on made-up sounds in a real browser, from the folder, served and read-only, and at 100,000 songs in five vaults; to be tried by the maintainer on a real vault, and in Safari |
| **Music videos and home videos** (Istanbul/QVideo): [qvideo](tools/qvideo/), a tool of its own: import, or use a folder where it lies; vaults for entertainment and for home videos; names read from brackets; a page with a player, from the folder or served, with search, playlists, stars and going on where you stopped; artists looked up. **In the box:** import of vaults, of plain folders, and of photos and videos in one go, and undo; the people in home videos as identities, on their pages beside their photos; artists, videos, people, subjects and days in the find box; scan, rebuild and look up from Settings; the videos of an older photo library moved to `Video/` | Built, tested on made-up videos in a real browser, from the folder, served and read-only, and at 50,000 videos in each of two vaults; to be tried by the maintainer on real videos, with the real sources, and in Safari and Firefox |
| **Notes from Obsidian** (Istanbul/Obsidian): import of a vault from a folder or a Git repository, with its history, update, and undo; a reader with links both ways, notes in notes, formulas, diagrams, search, tags, a calendar and earlier versions; notes on the pages of the identities they link to, on the dashboard and in the find box; *Update* and *Draw again* in Settings | Built, tested on made-up vaults in a real browser, from the folder, served and read-only, and at 10,000 notes with 1,500 commits; to be tried by the maintainer on real vaults, and in Safari and Firefox |
| **Photos in the box** (Istanbul/Phase1-QfotoIntegration): import a folder of photos or a whole qfoto library, undo, scan, rebuild and maps from Settings; the people in them as identities, close names in Names to match; the gallery in the left bar and on the dashboard; photos on each identity's page, one entry for each day; faces in place of initials, with another to choose; a box of photos alone | Built, tested on made-up photos in a real browser, from the folder, served and read-only, and at 50,000 photos of 500 people; to be tried by the maintainer on real photos, and in Safari |
| **The box and the master database** | Built |
| **Command line** (`caixa`, and Chattr's own `chattr-cli`) | Built |
| **Browser interface**: create a box, import wizard, jobs, people, browse, settings, Clean mail and Sort mail | Built, and tested in a real browser against the real `caixa serve` |
| **The box's pages** (InterfaceUpdates): a dashboard, the index with every identity as a tile whatever its source (Business is a category), filter, sort, Names to match (with Match all that have a suggestion), find, identity pages with a left bar and one calendar, the PDF page as a list of documents by category; the same from disk, with Caixa running and read-only; the index small at 5,000 identities and 20,000 mail conversations | Built, each screen approved by the maintainer from screenshots; tested in a real browser; to be tried on the maintainer's real box and in Safari |
| **Chattr's own browser page** (`chattr-cli serve`) | Built |
| **Search index and Ask** for documents | Built (full text and meaning, for PDFs) |
| **Search inside messages and mail** (full text, from the find box and an identity's page) | Built |
| **Personal model, the heirs' "Ask" experience** | Planned |
| **Read-only** (`caixa serve --read-only`: no tool on any page, every change refused), **Presentation mode** on its own port, **Docker image** | Read-only built; the rest planned |
| **More sources** (Twitter/X next; Slack, Telegram, Google Chat, other document formats) | Planned |
| **Windows** | Untested |

The known gaps of the collectors (for example, that iMessage attachments still in iCloud cannot be
fetched) are listed in [`docs/Documentation/Collector.md`](docs/Documentation/Collector.md#known-limitations).
Each project's briefing, requirements and ticket history are in
[`docs/ai/Istanbul/Phase1-Collector/`](docs/ai/Istanbul/Phase1-Collector/) and
[`docs/ai/Istanbul/Phase 1.5 - Mbox/`](docs/ai/Istanbul/Phase%201.5%20-%20Mbox/) and
[`docs/ai/Istanbul/Phase 1.5 - PDF/`](docs/ai/Istanbul/Phase%201.5%20-%20PDF/); qfoto's are in
[`docs/ai/Istanbul/Phase1.5/qfoto/`](docs/ai/Istanbul/Phase1.5/qfoto/), and those of photos in the box in
[`docs/ai/Istanbul/Phase1-QfotoIntegration/`](docs/ai/Istanbul/Phase1-QfotoIntegration/); qaudio's are in
[`docs/ai/Istanbul/Phase1QAudio/`](docs/ai/Istanbul/Phase1QAudio/), and those of audio in the box in
[`docs/ai/Istanbul/Phase1-QaudioIntegration/`](docs/ai/Istanbul/Phase1-QaudioIntegration/).

## Installation

Caixa runs on your own computer; nothing is sent anywhere. It is developed and tested on Linux, and
macOS is the target for iMessage. Windows is untested (and `caixa serve` does not support it yet).

### What you need

| You need | For | Notes |
| --- | --- | --- |
| **Python 3.10 to 3.14** | everything | Required. Not 3.15 yet: the package that reads HEIC photos does not exist for it. The install script finds one of these, or has Homebrew install 3.14; a newer Python can stay beside it. Chattr's Python packages (Jinja2, vobject, phonenumbers, tqdm, python-dotenv, Pillow, pillow-heif, ffmpeg-python) are installed with it; that is the only time the network is needed. |
| **Disk space** | every import | A box keeps its own copy of photos and recordings (your exports are never changed), so allow at least the size of the exports you import, and more for a large iMessage library. |
| **ExifTool** | needed for photos and videos; otherwise recommended | Reads all that a photo says of itself, for the photo library. For messages and posts, reads the date a photo was really taken, and writes the message date into photos that have none; writes the post's date and place into Facebook and Instagram pictures. Without it photos are dated by the message that carried them and nothing is written into them (a picture Caixa makes a JPEG of still gets its date and place). Install with your package manager (`brew install exiftool`, `apt install libimage-exiftool-perl`). |
| **FFmpeg** | recommended | Files recordings (voicemail, voice notes) as `.m4a`, which every browser plays; without it they are kept in their original format. Also prepares audio for local speech-to-text. |
| **Git** | only for notes in a Git repository | Reads the vault's commits. On a Mac it comes with Apple's command line tools (`xcode-select --install`). |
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
or apt on Debian and Ubuntu; on other systems it says what to install. It then makes `.venv` with a Python from 3.10 to 3.14,
installs Chattr, qfoto, qaudio, qvideo and then Caixa into it, and ends with `caixa doctor`. Running it again is safe.

Its options:

- `--languages "eng por"`: Tesseract's languages for scanned PDFs (English alone by default);
- `--dev`: also the test tools and the window's Node packages;
- `--no-system`: Python only;
- `--dry-run`: show the steps and do nothing.

`./tools/install.sh --help` lists every option.

By hand, the Python part is (if `python3` is newer than 3.14, write `python3.14` instead):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e tools/chattr -e tools/qfoto -e tools/qaudio -e tools/qvideo -e ".[ocr]"
```

All five go in one command, **Chattr, qfoto, qaudio and qvideo first**: Caixa depends on them by name, and an
unrelated project named Chattr exists on PyPI, so they must come from `tools/`. This also installs
`chattr-cli`, `qfoto`, `qaudio` and `qvideo`, their own commands, which work without Caixa.

Check it worked:

```bash
caixa --version         # caixa 0.5.1
caixa collectors        # lists the collectors (iMessage, WhatsApp, Messenger, mail, Google Voice, voicemail, PDF documents, photos, music and spoken word, videos, notes from Obsidian)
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
caixa import obsidian ~/Documents/Notes --box ~/Our\ Box     # notes: the first time, and again whenever they changed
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
browser on its address (the printed `http://127.0.0.1:…/`, which any browser on this computer can open: paste it
into another to try the window there; `--no-browser` only prints it). Run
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

**The box's pages.** The index at the top of a box (`index.html`) opens on a dashboard and has a sidebar of what the box holds, a **find box** at its top, identities as tiles you can filter, sort and jump through by letter, **Names to match** (the names imports found, each matched to an identity or made one), an identity page for each identity with its years and sources as toggle buttons and one calendar, a page for the PDFs, **Photos** (the gallery of your photos), **Audio** (the player, with an entry for each vault), **Video** (the page that plays your videos, with an entry for each vault), **Obsidian** (the reader of your notes, with an entry for each vault), and under **Social** each platform's dashboard, posts, photos by album, videos and friends or followers. The same pages work three ways: opened straight from the folder (browse, filter, find names, titles and tags), with `caixa serve` (also search inside texts, and every tool that changes the box), and with `caixa serve --read-only` (reading and searching, no tool). The index stays small however much the box holds: its long lists load from a hidden `.data/` folder as you scroll. What each part does is in [`docs/Documentation/Collector.md`](docs/Documentation/Collector.md#the-boxs-index-page), and how a new source adds its entry, card and links in [How a source joins the pages](docs/Documentation/Collector.md#how-a-source-joins-the-pages).

## Chattr, qfoto, qaudio, qvideo and their mirrors

Chattr lives in `tools/chattr/`, qfoto in `tools/qfoto/`, qaudio, for music and spoken word,
in `tools/qaudio/`, and qvideo, for music videos and home videos, in `tools/qvideo/`. Each is mirrored to its own repository
([Chattr](https://github.com/tonyknight/Chattr), [qfoto](https://github.com/tonyknight/qfoto),
[qaudio](https://github.com/tonyknight/qaudio), qvideo) by a workflow, `.github/workflows/mirror-chattr.yml`, `mirror-qfoto.yml`,
`mirror-qaudio.yml` and `mirror-qvideo.yml` (a fast-forward of
`git subtree split`, never forced). Each needs a write token for its repository, stored as the
repository secrets `CHATTR_MIRROR_TOKEN`, `QFOTO_MIRROR_TOKEN`, `QAUDIO_MIRROR_TOKEN` and `QVIDEO_MIRROR_TOKEN`. The maintainer creates them once;
the steps are in [`tools/mirror/README.md`](tools/mirror/README.md).

## Contributing

Work is organized into release trains and projects with
[Bora](https://github.com/tonyknight/Bora). Start with [`AGENTS.md`](AGENTS.md) and the
project's briefing and requirements. Tests use synthetic data only: never commit real personal
data.

## License

Caixa is free software, licensed under the **GNU General Public License, version 3 or later
(GPL-3.0-or-later)**; qfoto, in `tools/qfoto/`, qaudio, in `tools/qaudio/`, and qvideo, in `tools/qvideo/`, are under the MIT License. See [`LICENSE`](LICENSE) for the full text and [`NOTICE`](NOTICE) for
copyright and included components.
