---
hierarchy:
- Istanbul
- Obsidian
last_reviewed: 2026-12-30
focus: "Obsidian vaults in the box: Markdown files only, unchanged; a reader that opens with nothing running; a repository's history of its notes, brought up to date from its commits; links to known identities"
---


# Obsidian Requirements

**Draft of 2026-12-30, waiting for the maintainer's approval.** Decisions marked **(M)** are the maintainer's own; the others are
proposed, and approved with this file.

## Overview

A vault is a folder of Markdown files with links between them. Caixa takes the notes in as they are, under `Obsidian/` in the box, and
makes one page to read them, which opens from the folder with nothing running. When the vault is a Git repository, the box gets the
history of its notes too, and *Update* makes the box follow it: what was added, changed, moved or removed there is so in the box. Caixa never changes a note, and never writes to a vault.

One companion is written in ticket 1, and is part of these Requirements: `(2026-12-30) Obsidian Rules.md` ("the Rules"), in this folder.
It says exactly how links, tags, properties and dates are read. Where the two differ, this file wins. What it says of Obsidian is taken from
Obsidian's own help, as published on 2026-12-27.

## Goals

- Bring all notes of a vault into the box, unchanged, so that Obsidian could open them again.
- Make them readable link by link, with nothing but a browser.
- Follow a repository: its notes, its folders and its history, without ever writing to the vault.
- Show notes on the pages of the identities they link to, and leave *Names to match* as it was.
- Give the coming search project (PerfPhaseB) the text, headings, tags, dates and links of every note.

## Non-goals

In this version:

- Obsidian's graph of all notes.
- Links inside a Mermaid diagram.
- Leaving out some folders of a vault, or bringing in several vaults at once.
- Finding people by their names in running text.

Not at all:

- Any file that is not Markdown (M): pictures, PDFs, sound, video, canvases, Bases.
- Plugins and themes, and what only they can draw (M).
- Editing notes in Caixa, or sending anything back to a vault (M).
- Asking GitHub or any other host, Obsidian Sync, Obsidian Publish.

## Architecture

### Decisions

**Where it lives**

- **D1. In Caixa itself,** in `caixa/obsidian/`, with the importer `obsidian`. There is no tool of its own: Obsidian is that tool.
- **D2. The folder is `Obsidian/`** (M), with a folder for each vault, `index.html` above them, and what that page needs in `Obsidian/.reader/`.
  Nothing of the reader lies inside a vault.
- **D3. Every note is an item of the master database** (type `note`, service `Obsidian`, conversation the vault's name, private like
  everything else), with every change in the change log. So the search of the box finds words in notes without further work.
- **D4. Four Python packages are added:** `markdown-it-py`, `mdit-py-plugins`, `nh3` and `PyYAML`, all under the MIT licence. The first and the last come with
  qaudio already. `nh3` comes ready-made for every Python from 3.9 on, so that nothing has to be built. KaTeX (0.6 MB) and Mermaid (2.7 MB), both MIT, are shipped with Caixa and named in `NOTICE`.

**What comes in**

- **D5. Only files that end in `.md`,** in capitals or not (M). Hidden files and folders stay out, and with them `.obsidian`, `.trash` and `.git`; so do
  links of the file system, which can lead anywhere. How many files of which kind stay out is said.
- **D6. Byte for byte,** under their own names and in their own folders. Each copy is checked. A file that is not text in UTF-8 comes in all the same; what can be read of it is shown.
- **D7. A vault is the folder that is chosen.** `.obsidian` is not needed. A folder that itself is no vault and has several in it is refused, and they are named. So is a folder without a Markdown file.
- **D8. A vault has the name of its folder,** or another that is given at its first import. It is known again by the folder it came from; one that was moved is chosen from those in the box.
- **D9. Two of Obsidian's settings are read,** when they are there: how daily notes are named, and *Strict line breaks*. Nothing else in `.obsidian` is opened.

**A vault that is no repository**

- **D10. Importing it again brings the box up to date:** new notes come in, changed ones are replaced. A note with another name or folder and the same text is the same note, moved.
- **D11. A note that is gone from the vault stays in the box,** marked *no longer in the vault*.
- **D12. A note that someone changed inside the box is never lost.** When its turn comes to be replaced, the changed one is kept beside it as `Boat (changed in the box).md`, and that is said.

**A vault that is a repository** (M)

- **D13. A folder is a repository** when `.git` is its own and it has a commit. The branch that is checked out counts. Any other folder, one deep in a larger repository too, is a vault of the first kind, and the preview says so.
- **D14. The box gets a repository of its own,** `Obsidian/My Vault/.git`, with every commit that touched a note: date, author, message, and merges. Git's `fast-export` and `fast-import` do it.
  The commits get other numbers than in the vault, and Caixa keeps the list of which belongs to which. Tried on made-up vaults: 10,000 notes with 1,500 commits in 3 seconds, and an update in 0.2.
- **D15. Reading a repository runs nothing and asks nobody.** Hooks, filters, file monitors and every connection are switched off for these calls, and no lock is taken in the vault.
  What is not committed is found by Caixa itself, by comparing the files with the last commit, since Git would run filters for that.
- **D16. The box follows Git** (M). After an *Update* it has the notes, the folders and the history that the vault's branch has, no more and no less. *Update* is the same as importing the vault again, and takes in only what changed.
  When the history was rewritten, the new one takes the place of the old one: a note that was taken out of Git's history is gone from the box's too. What an update takes out is kept only for as long as the update can be undone (D39).
- **D17. A note that is removed from Git is removed from Caixa** (M): its file, its item in the master database, its place in the reader, in the search, and on the pages of identities. As in Git, its earlier versions stay in the history until they are taken out there.
  **Folders that are reorganized are reorganized in the box** (M): notes move with them and stay the same notes, where Git sees them as renamed, and a folder that is left empty goes.
  D12 holds here too: what someone changed or added inside the box by hand is never lost.
- **D18. A vault that has become a repository** since its first import gets its history at the next one, and from then on D16 and D17 hold. The preview names the notes that will leave the box because Git does not have them.
- **D19. Names and addresses of those who committed** are a part of the history and come with it. They are not matched with identities.

**Reading a note**

- **D20. A link leads where Obsidian leads.** First the path from the top of the vault, then from the note's own folder, then the one note with that name. Of several with that name, the one in the same folder comes first, then the one with the shortest path.
  Capitals do not matter, nor how accents are encoded. An alias is no destination, as in Obsidian.
- **D21. Properties** are read as YAML or JSON, for data only. A block that cannot be read is shown as it is, and the note comes in. `tag` and `alias`, which Obsidian has given up, are read as `tags` and `aliases`, because old notes have them.
- **D22. Tags** are those in the text and in the properties. `#boat/repairs` belongs to `#boat` too. A number alone is no tag, and nothing in code is.
- **D23. When a note was written:** the first of these that says it. Its property `created`, `date created`, `created_at`, `creation date` or `date`; its name, for a daily note; its first commit; the date of its file. The last is marked as weak.
  When it last changed: its last commit, else the date of its file.
- **D24. Its text for searching** is the title, the aliases, and what is read on the page, without signs and without comments.

**Drawing a note**

- **D25. As Obsidian does:** links, notes in notes, headings, lists, tasks with any sign, tables, footnotes, highlights with their colours, callouts of all types (folded too), code, properties, and tags.
  A line break in the file is one on the page, unless the vault says *Strict line breaks*.
- **D26. Formulas and diagrams** are drawn in the browser, by KaTeX and Mermaid, which are loaded only for a note that has some. One that they cannot read is shown as its text.
- **D27. HTML in a note is cleaned** by a list of what is allowed. Scripts, forms, frames, styles and everything that would load something are taken out.
- **D28. In place of a file that is not in the box** stands its name: *boat.jpg (not in the box)*. In place of a picture on the internet stands a link to it. A plugin's block is shown as its text, and a drawing kept in a
  Markdown file (Excalidraw) as its name.
- **D29. A link to a note that was never written** looks different and leads nowhere, or to the identity of that name (D33).

**The reader**

- **D30. One page for all vaults,** in the manner of the other pages: data as scripts, since a page opened from a folder can load nothing else. A vault is drawn anew as a whole each time: 10,000 notes took 1.4 seconds with three processes. So no page can be out of date.
- **D31. The vaults and their folders on the left, the note in the middle.** Beside it: its headings, its properties, when it was written and changed, and **which notes link to it, each with the line in which it does.** On a phone, one after the other.
  Every note has an address, `Obsidian/index.html#vault=My%20Vault&note=Projects/Boat`, and the browser's *Back* works.
- **D32. Finding:** titles and aliases while typing, then words. `"in quotes"`, `tag:boat`, `folder:Projects` and `year:2020-2023` as in the other pages. All tags are listed with their numbers, and a calendar shows the days that have a daily note. The words of a
  vault are loaded at the first search; for 30 MB that took 0.15 seconds, so no index is made for it.

**In Caixa**

- **D33. Only known identities are matched** (M). A link counts when the name of the note it leads to, `Ana Cruz` in `[[People/Ana Cruz|Mum]]`, is exactly an identity's name or one of its other names, capitals and accents aside. It counts in the text and in
  the properties, whether the note exists or not. Telephone numbers, addresses and user names never count. Nothing is added to *Names to match*, and no identity is ever made.
- **D34. An identity's page** lists the notes that link to them under *Obsidian*, and the note with their own name first. The reader leads from that note back to their page. When an identity is made, renamed, merged or removed, this follows with the other pages.
- **D35. Everywhere the others are:** the left bar with each vault, a card on the dashboard, *Across the years* by the day a note was written (weak dates left out), the find box with titles and aliases, the search for words, and the box's `README.md`.
- **D36. The preview says** which kind of vault it is, how many notes, from when to when, how many commits, which files stay out, how many notes have changes that are not committed, how many links lead nowhere, and which identities are linked to.
  For a vault that the box has: what is new, changed, moved and gone.
- **D37. Settings has a card *Obsidian*,** with each vault, its notes, when it was brought up to date and to which commit, and the buttons *Update* and *Draw again*. *Update* says so when the vault's folder is not there.
- **D38. An earlier version** of a note can be read in the reader when Caixa is running: a list of the days on which it changed, and the note as it was on each.
- **D39. Undo** puts back what an import replaced or moved, takes out what it brought, and puts a repository back to the commit it was at. **A reset** of the box takes the vaults out, as it does with everything imported; a file that someone else put there stays and is named.

### Components

| Part | What it does |
|---|---|
| `caixa/collectors/obsidian.py` | what the importer is, its preview, and its run |
| `caixa/obsidian/vault.py` | what is in a vault, its two settings, what stays out |
| `caixa/obsidian/reading.py`, `links.py`, `dates.py` | properties, tags, links, headings, text, dates |
| `caixa/obsidian/git.py` | reading a repository safely, its history, what is not committed |
| `caixa/obsidian/store.py`, `importing.py`, `undo.py` | the master database, bringing up to date, putting back |
| `caixa/obsidian/drawing.py` | a note as clean HTML, and the reader's data |
| `caixa/obsidian/people.py`, `pages.py` | identities, and the box's own pages |
| `caixa/obsidian/page/` | the reader: `index.html`, its scripts and its look, KaTeX, Mermaid |
| `web/src/client/pages/ObsidianSection.tsx` | the card in Settings |

### Data model

One migration of the master database (version 14). A note's text is its item's `text`; the file in the box stays the original.

| Table | What it holds |
|---|---|
| `note_vaults` | name; kind (`folder`, `repository`); the folder it came from; branch; the vault's commit and the box's; when it was brought up to date; the import that made it |
| `notes` | the item; vault; path; title; aliases; properties (JSON); when written, from what, and when changed; number of versions; the file's SHA-256; since when it is gone from the vault |
| `note_links` | the item; its place in the note; what was written; the item it leads to, if there is one; heading or block; whether it shows the note or only links to it; the words shown; the line around it |
| `note_tags` | the item; the tag as written, and in small letters; from the text or the properties |

- A note's id is made once, from its vault and its first path, and stays with it when it is renamed.
- `item_people` holds the identities a note links to, with the role `mentioned`.
- Headings and `^blocks` are not kept: they are in the file, and the search project splits it by them.

### Key flows

- **Import:** choose the folder; look at the preview; copy the notes, or carry over the history; read them on all processor cores but one; find where each link leads, over the whole vault, since a new note can make an old link work; write the items and the change log; match identities; draw the reader; bring the box's pages up to date.
- **Update:** the same, from the vault's folder that is known. Only notes that changed are written, and only those are in the change log.
- **Reading:** the page loads the list of notes, then the notes near the one that is opened, and the words at the first search.
- **A change to an identity:** the links that are kept are matched again. No file is read for it.

## Requirements

**Notes and reader**

- **R1. Made-up vaults:** a small one of the synthetic family, with every rule in it, as a folder and as a repository with renames, a reorganized folder, a deletion, a merge, a rewritten history, pictures and changes that are not committed; one full of hostile pieces; and a large one of 10,000 notes, made by a script.
- **R2. Reading** follows D20 to D24 and the Rules, with a test for every line of the Rules' tables.
- **R3. Drawing** follows D25 to D29.
- **R4. Nothing in a note can run, load or send anything,** both from the folder and with Caixa running.
- **R5. The reader** does what D30 to D32 say, with nothing running, in Chrome, Safari and Firefox of the last two years, with the keyboard, in light and dark, and on a phone's width.

**Importing**

- **R6. A folder** comes in as D5 to D12 say. Stopped or killed at any moment, it can be run again, and ends the same.
- **R7. A repository** comes in and is brought up to date as D13 to D19 say, stopped or not. The vault, `.git` included, is the same before and after, byte for byte.
- **R8. Without Git** on the computer, a repository is refused with a sentence that says what to install. A vault of the first kind needs none.
- **R9. Undo and reset** do what D39 says.
- **R10. The change log** has exactly one line for each note that is new, changed, linked anew or gone, and none for the others.

**In Caixa**

- **R11. Identities** are matched as D33 and D34 say.
- **R12. The box's pages, the find box, the search, the preview, Settings and the command line** do what D35 to D38 say. `caixa import`, `caixa again` and `caixa undo` work as for the others.
- **R13. A box that is only read** (`caixa serve --read-only`) shows the reader and the earlier versions, and offers no change.

**Speed,** for the large vault (10,000 notes, 30 MB), in the development container with four processor cores, the box's other pages not counted:

- **R14.**

| | At most |
|---|---|
| The reader opens | 1 second |
| A note opens | 0.1 seconds, 0.3 when it is the first of its part |
| Titles found, for each key | 0.05 seconds |
| Words found, the first time / after that | 1 second / 0.1 seconds |
| Import from a folder | 60 seconds |
| Import from a repository with 1,500 commits | 90 seconds |
| Update with 5 changed notes | 15 seconds |
| Update with nothing new | 5 seconds |

## Acceptance criteria

- [ ] The made-up vault comes in both ways, and every link in it leads where the Rules say.
- [ ] The copy in the box is the same as the vault's Markdown files, byte for byte, and nothing else of the vault is in the box or in its history.
- [ ] A vault, its `.git` included, is unchanged by every import, update and refusal.
- [ ] A hostile vault runs nothing, neither through Git nor in the page, and no request leaves the page.
- [ ] After a rename, a reorganized folder, a deletion, a merge and a rewritten history, the box has the same notes, folders and history as the vault's branch, and nothing of what was removed is found in any page or search.
- [ ] *Names to match* and the list of identities are the same before and after an import.
- [ ] `[[Ana Cruz]]` brings the note to Ana Cruz's page; after a merge it is on the page of the one who stayed.
- [ ] An undo brings the box back to what it was, for a first import and for an update.
- [ ] The speeds of R14 are met.
- [ ] **The maintainer's own vaults,** one of each kind if there are both, come in and read well.

## Testing requirements

- **Per ticket:** its own tests and those of the code it touches, their independent parts side by side.
  - Python: `PYTHONUNBUFFERED=1 python -m pytest -q <files>`
  - Types: `python -m mypy --python-version 3.12 caixa` (no new errors)
  - The window and the reader, with Playwright's Chromium: `pnpm --dir web exec vitest run <files>`
- **Speed (R14):** a test of its own, marked slow, run in tickets 4, 6, 9 and 17.
- **Project verify command,** once at the end: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && pnpm --dir web test && python -m mypy --python-version 3.12 caixa`.
  Four older tests of Caixa about scans and PDFs fail in the development container; no other may.
- **Fixtures:** made-up vaults only. Repositories are made by the tests, with fixed dates and made-up authors.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification passed (RED, then GREEN)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] The ticket's tests and the suites it touches pass; mypy shows no new errors
- [ ] For a ticket that changes a page or a screen, its screenshots, light and dark, were looked at
- [ ] The built window is rebuilt and committed when `web/src` changed
- [ ] No documentation only in an agent-specific location
- [ ] No real notes, personal data, secrets or generated databases staged
- [ ] Committed with `bora dev commit`: one ticket to a commit, the maintainer its author, `Agent:` the last line
- **Branches:** tickets are committed on `2026-Istanbul/Obsidian`, merged into `working` when the project is done; `main` is production only.

## Tasks Breakdown

Each item becomes a ticket, in this order.

**Stage 1. The rules, and the reader first**

1. **The Rules, and the made-up vaults** (R1; D1).
2. **Reading a note:** properties, tags, links, headings, dates, text (R2; D20 to D24).
3. **Drawing a note** as clean HTML (R3, R4; D4, D25, D27 to D29).
4. **The bare reader:** vaults, folders, a note, links, from the folder; and the speed trial (R5, R14; D2, D30).

**Stage 2. A vault from a folder**

5. **The master database:** migration 14, items, links, tags, the change log (R10; D3).
6. **Import from a folder:** what comes in, the preview, copying, importing again, the command line (R6; D5 to D12, D36).
7. **Undo, reset, and drawing again** (R9; D39).

*Here the maintainer can bring in a vault with a command, and read it.*

**Stage 3. A vault from a repository**

8. **Reading a repository safely, and carrying its history over** (R7, R8; D13 to D15, D19).
9. **Update:** new commits, renames, reorganized folders, deletions, a rewritten history, a vault that has become a repository, undo (R7, R9; D16 to D18).

**Stage 4. The whole reader**

10. **Notes in notes, and the way back:** which notes link here, headings, properties, notes never written (D29, D31).
11. **Formulas and diagrams** (D26).
12. **Finding:** search, tags, the calendar (D32).
13. **Earlier versions** (R13; D38).

**Stage 5. In Caixa**

14. **The box's own pages:** left bar, dashboard, years, find box, search, README (R12; D35).
15. **Identities** (R11; D33, D34).
16. **The window:** the import screen, the card in Settings, *Update* (R12; D36, D37).
17. **Documentation, the speeds again, and the project's verify command** (R14).
18. **The maintainer's trial** with real vaults.

## Risks and assumptions

- **Obsidian's help does not say everything,** such as which of several notes with one name is meant (D20). The maintainer's trial decides where the reader differs from what Obsidian does.
- **Real vaults hold what no made-up one does.** A note that cannot be read is shown as its text and named, and never stops an import.
- **Mermaid needs styles inside the page,** which the policy of the other pages forbids. The reader gets a policy of its own, which still allows no foreign script and no connection. If Mermaid cannot live with that, diagrams are shown as text.
- **Only Chromium can be tried in the development container.** Safari and Firefox are for the maintainer's trial.
- **Very long histories,** from plugins that commit every few minutes, were not measured. Only the first import is slow with them.
- **Notes in a vault can be about other people,** and are private in the box by default. Nothing in this project shows them to anybody else.
- **A vault can be on a drive in the cloud** whose files are not all on this computer. A file that cannot be read is named, and is not taken as deleted.

## Open questions

None that stops the work. Three choices are worth a look before approving:

1. **D11:** a note deleted from a vault that is **no** repository stays in the box, marked. With a repository, the box follows Git (D17).
2. **D23:** the names of the properties that count as a note's date. If your notes use another, it is added.
3. **D39:** a reset takes the vaults out, as it does with messages and documents, and unlike photos, audio and video.
