---
hierarchy:
- Istanbul
- Phase1QAudio
last_reviewed: 2026-12-29
focus: "qaudio on its own: from folders of music and spoken word to vaults with a fast player that opens with nothing running"
---


# Phase1QAudio Requirements

**Approved by the maintainer on 2026-12-25.**

## Overview

qaudio takes in folders of audio files and makes vaults that last: ordinary files in ordinary folders, everything
their tags say in a readable database beside them, what was looked up about the artists in Markdown files, and one
page to search, read and listen, which opens from the folder with nothing running. A vault has a purpose: music, with
the artist in the centre, or spoken word, with the show in the centre.

This is the first of two projects. This one builds qaudio on its own, in `tools/qaudio/`, mirrored to its own
repository as qfoto is. The second puts it into Caixa. What the second needs from qaudio is built here (D34 to D36).

Two companions were written in ticket 3, in the manner of qfoto's, and are part of these Requirements. They are kept with the tool, in
`tools/qaudio/docs/`, so that its own repository has them:

- `(2026-12-25) qaudio Schema.md` ("the Schema"): the database, and which tag each value comes from;
- `(2026-12-25) qaudio Rules.md` ("the Rules"): folders and names, fingerprints, duplicates, dates, names, scans, covers.

Where this file and a companion differ, this file wins.

## Goals

- Turn folders of audio into vaults, safely, by copying, moving, or using a well-kept folder where it lies.
- Read what the tags say, bring together what is one artist, and lose nothing.
- Give a player that is really fast on a fast computer and usable on a slow one, at 100,000 recordings.
- Put everything about an artist or a show in one place, with a text and a picture.
- Keep what was looked up, the playlists and the owner's own words in files that a person can read.
- Serve music and spoken word with one tool, so that a third purpose is a small step.
- Give Caixa what it needs to bring vaults into a box.

## Non-goals

In this version:

- Playing on other devices or for other people over the network, and the accounts that needs.
- Changing tags. qaudio says what is missing or untidy; the owner corrects it in a program made for that.
- Playlists that reach over several vaults.
- Cutting a file that holds several episodes, or a whole album, into its parts.
- Importing from the browser: importing is a command here, and a screen in Caixa in the second project.

Not at all:

- Streaming services, copying CDs, or removing copy protection.
- Recognizing an unknown song by its sound.
- Reading another program's private database. A file that a program writes for others, such as Apple Music's export, is
  read.

## Architecture

### Decisions

**The tool**

- **D1. A Python package with a command, `qaudio`,** in `tools/qaudio/`: Python 3.10 or newer, MIT. It never imports
  Caixa, Chattr or qfoto.
- **D2. The page is plain HTML, CSS and JavaScript, with no build step,** as in qfoto.
- **D3. qfoto is where it starts.** What is not about photos is taken over: the lock, the log, the database's versions,
  dates, the workers, safe copying, names of files, the settings, the questions, serving, the search box and its language,
  the panels. Each tool carries its own copy, so that each can be installed alone. The parts that are the same but for the
  tool's name are listed in a test, which fails when one is corrected and the other is not.
- **D4. Tags are read with `tinytag`** (MIT, plain Python), not with exiftool. In the trial below it kept several artists
  apart where exiftool joined them with a `/`, which cannot be undone for a band with a `/` in its name; it gave
  the players of each instrument; and it was over twenty times faster. For the few formats it does not know, FFmpeg's
  own reader is used. mutagen, the best known, is GPL.
  *Found in ticket 6:* tinytag joins tags that must stay apart (`ARTIST` with `ARTISTS`, `DATE` with `YEAR`, a comment with a
  description), so that a song tagged by MusicBrainz' own program would have three artists. qaudio therefore reads ID3, MP4 and
  Vorbis tags itself, each under its own name; tinytag reads WMA, the fields of WAV and AIFF, and what the sound is like.
- **D5. FFmpeg is optional.** It converts (D12) and measures loudness (D15). Without it, a library of MP3, AAC and FLAC
  still comes in and plays; qaudio says once what is left out and how to install it.
- **D6. What it installs is compatible with MIT:** tinytag, Pillow (covers), PyYAML, and markdown-it-py (Markdown to HTML).

**Vaults**

- **D7. A library is a folder with vaults in it.** Each vault is a folder of its own and whole in itself, with its
  own page. The library has one more page, which shows all of them in one player. Vaults directly inside the library are
  found by themselves.
- **D8. A purpose is a description, `purpose.yaml`:** what stands in the centre and what it is called, how files are filed,
  which columns a list has, how it plays, what is looked up, and which templates are used. qaudio comes with `music` and
  `spoken`. A vault carries its own copy, so it does not need qaudio to know what it is.
- **D9. qaudio's own folder is `.qaudio/`,** in each vault: the database, the settings, covers, the page's data and
  scripts. Visible are only `index.html`, `Playlists/`, and the texts and pictures beside the music.
- **D10. A folder used where it lies** is indexed and nothing in it is moved, renamed or converted. Everything qaudio
  makes is then in `.qaudio/`, but for `index.html` and `Playlists/`. What a browser cannot play there gets a copy that it
  can, in `.qaudio/playable/`. This suits a folder that another program goes on keeping, such as Apple Music's.

**Taking audio in**

- **D11. Copy by default, or move,** with qfoto's safeguards: an original goes only after its copy is checked byte for
  byte and recorded, and the original of a converted file never goes.
- **D12. Only what every browser plays is in a vault that qaudio files.** What counts is the sound inside, not the
  file's ending:

  | Comes in as | In the vault |
  |---|---|
  | MP3; AAC in `.m4a`, `.m4b`, `.mp4`; FLAC | the same file, byte for byte |
  | AAC without a container (`.aac`) | the same sound, put into an `.m4a` |
  | Apple Lossless, WAV, AIFF | FLAC, at the same depth and rate: nothing is lost |
  | WMA, Ogg Vorbis, Opus, Monkey's Audio, Musepack and others FFmpeg reads | AAC at 256 kbit/s |
  | copy-protected songs | not taken; named in the summary and the log |

  Tags and cover are carried over, and the source's fingerprint is kept.
- **D13. A recording is known by its sound.** Its fingerprint is the SHA-256 of the audio data alone, without tags,
  covers or anything else around it. The Rules say exactly which bytes, for each format, so that another program can work it
  out. A corrected tag or a new cover changes nothing for playlists, plays, stars or links.
- **D14. Duplicates.** The same sound twice is taken once, and the summary says so. The same song in two qualities is two
  recordings: both are taken, and shown as probably the same.
- **D15. Even volume.** Each recording's loudness is measured once (EBU R128), and each album's as a whole, to be played at
  -18 LUFS. From the folder a page can only turn a song down, so louder ones are lowered and the rest stay as they are. An
  album played in its order keeps its own differences. Measuring runs after the import; one can already listen.
- **D16. Filing music:** `Artist/Year Album/01 Title`. The artist is the album's artist, else the song's without its
  guests. `1-01` when an album has several discs. No year: no year. An album of many artists is in `Various Artists/`, with
  `01 Artist - Title`. What has neither artist nor album is in `Unsorted/`, under its own name.
- **D17. Filing spoken word:** `Show/Year/1942-06-17 Title`, and `Show/Undated/Title` without a date. The show is the
  artist's name, else the album's artist's, else the show's own tag or the album, else what the file's name or its folder says.
  Episodes stand by show, date and title. A show's picture is the one most of its files have. The date is the tag's, else the
  one at the start of the title or in the file's name; two digits for the year mean 1920 to 2019. (The artist first, and the
  picture from the files: changed by the maintainer on 2026-12-28; before, the album came first.)
- **D18. A scan moves nothing,** but for what is in `Unsorted/` or `Undated/` and has gained what it lacked, as in qfoto. A
  file moved or renamed by hand is followed by its fingerprint. An episode in the folder of what was its show is moved to
  that of its artist (agreed with the maintainer on 2026-12-29); one in a folder that a person named otherwise stays.
- **D19. Bought files name their buyer.** Songs from the iTunes Store carry the buyer's name and account. qaudio does not
  put them into the database, the page or the log.

**Names**

- **D20. Everyone is one kind of name:** artists, guests, composers, conductors, players, hosts, cast, shows and stations
  are in one table, and what they did on a recording is a credit with a role. So a composer has a page as an artist does.
- **D21. What is plainly one artist is brought together:** the same but for capitals, accents, signs, spaces, or `The` in
  front or behind; or the same MusicBrainz number. Guests are recognized by `feat.`, `ft.` and `featuring`, in the artist
  or the title. A name with `&`, `,` or `/` in it is never cut apart, unless the tag itself keeps several.
- **D22. What is only probably one** waits in a list. The answers are in `.qaudio/names.yaml`: which spellings are one, and
  which are not. It may be written by hand.

**Looking things up**

- **D23. The sources** are MusicBrainz for facts; Wikidata, Wikipedia and Wikimedia Commons for text and pictures; Cover Art
  Archive for a cover neither the file nor its folder has. All are asked through the interfaces they offer to programs. qaudio
  names itself and its repository when it asks, as they require, and nothing about the person using it.
- **D24. By itself, after an import or a scan, for what is new;** `look_up: off` in the settings, or the menu, ends it.
  Looked up are all artists and shows, their albums, and anyone else credited on ten or more recordings (every artist since
  2026-12-27; before, those with a folder).
- **D25. The right one, or none.** A MusicBrainz number in the tags decides. Without it, the name must be the same and at
  least one album in the vault must be theirs; or, when no album tells, songs in the vault (since 2026-12-27). Everything else is
  put on the list *To check*, with the candidates, and is written only when the owner has chosen; but not those who are only
  on albums of others.
- **D26. One Markdown file for each,** `about.md`: facts in fields at the top, then the text, then `Notes`. It stands in the
  artist's, show's or album's folder, with `artist.jpg` or `show.jpg`, and `cover.jpg`. For someone without a folder, and in
  a folder used where it lies (D10), it is in `.qaudio/about/`. A scan reads such a file wherever it is: what it is about is
  in its fields.
- **D27. What a source answered is kept too,** in `.qaudio/found/`. So a changed template, or a rebuilt vault, needs no new
  look-up; and qaudio can tell what the owner changed in `about.md`, and leaves that alone for good.
- **D28. Two templates for each kind:** one in Markdown, which says which fields and headings `about.md` has, and one in HTML,
  which says where the page shows them. A field without a value is not shown. A vault can have its own of either, in
  `.qaudio/templates/`. A field the owner adds is shown as a further fact.
- **D29. Credit is part of the page:** where a text is from, its licence, and the photographer and licence of a picture.

**The page and the player**

- **D30. One page.** Browsing changes what is shown and the address, never the page, so the music does not stop. The address
  holds the view, not what is playing.
- **D31. One index, loaded once and searched in the browser,** in script files, as in qfoto: for each recording only what lists and
  the query need. Credits, texts and lyrics are in other pieces, loaded when they are looked at. With several vaults, each
  brings its own, and is loaded when it is first opened or searched.
- **D32. Two players take turns.** The next song is made ready while one plays, and started a hair before the end: in the
  trial, silence between two songs of an album fell from 9 to 19 ms to under 0.2 ms. With the service, songs that follow each
  other on an album are joined exactly.
- **D33. Nord, light and dark,** following the computer.

**For Caixa**

- **D34. The lasting link:** `index.html#recording=<fingerprint>`, and `#artist=…`, `#album=…`, `#show=…` by name.
- **D35. The names file** (D22) can also say which name is a person Caixa knows, and which page to link to; and where the way
  back leads. Without it nothing is missing.
- **D36. Everything the command does can be called from Python,** with progress, cancelling and a result. Each recording knows the
  import that brought it, so that an import can be undone without touching anything else.

### The query

qfoto's language, with fields of its own. Words and `field:value` pairs; a recording must match them all. Capitals, accents
and signs make no difference, `-` in front means not, and a comma between values means either.

| Write | To find |
|---|---|
| `ferry` | the word in a title, artist, album, show, composer or genre |
| `artist:"The Paper Lanterns"` | what they made or were a guest on, by any spelling |
| `with:"Rui Prado"` | any credit: player, composer, conductor, host, cast |
| `album:`, `title:`, `composer:`, `show:`, `station:` | in that place only |
| `genre:jazz` | the genre |
| `year:1975`, `year:1955..1965`, `date:1942-06` | when it came out, or was broadcast |
| `added:2004`, `played:2005`, `plays:50..`, `stars:4..` | what you did with it |
| `heard:no` | episodes not yet heard |
| `lyrics:"lights go out"` | the words of the song; the lyrics are loaded then |
| `playlist:"Driving to Porto"` | what is in a playlist |
| `length:..3:00`, `format:flac` | how long it is, and its kind of file |
| `missing:cover` | without a `cover`, `year`, `genre`, `artist`, `album`, `date` |

### Components

In `tools/qaudio/src/qaudio/`. Those marked * begin as qfoto's.

| Part | What it does |
|---|---|
| `schema`*, `database`*, `lock`*, `log`*, `config`*, `files`* | The tables and their versions, one qaudio at a time, the log, the settings |
| `purposes` | Reading `purpose.yaml`; the two that come with qaudio |
| `vault`*, `library` | A vault's folders and state; the vaults of a library |
| `sound` | What is inside a file, its fingerprint, whether it is protected |
| `tags` | tinytag's answers to columns and credits |
| `names` | Bringing names together, guests, `names.yaml` |
| `dates`*, `naming`* | Dates in tags and file names; folders and names |
| `intake`*, `copying`*, `convert`, `loudness` | Taking files in; FLAC and AAC; measuring |
| `scan`*, `rebuild`* | Keeping in step; making the database again from the files |
| `covers` | Covers and pictures in two sizes, each kept once |
| `lookup/` | One module for each source, the matching, the pace |
| `about` | `about.md`: writing, reading, what the owner changed, to HTML |
| `playlists`, `history` | JSPF files; Apple Music's export, stars and plays |
| `index`* | The page's data files, only those that changed |
| `serve`*, `commands`*, `cli`*, `interview`* | The local service, the Python calls, the command, the questions |
| `page/` | The page, its styles, templates and scripts: `query`*, `search`*, `panel`*, `list`, `artist`, `album`, `show`, `player`, `queue`, `playlists` |

### Data model

```text
<Library>/                             for example Audio
  index.html                           all the vaults in one player
  .qaudio/                             the page's scripts, and which vaults there are
  Music/                               a vault
    index.html                         this vault alone
    The Paper Lanterns/
      about.md  artist.jpg
      1976 Night Ferry/
        about.md  cover.jpg
        01 Night Ferry.mp3
    Various Artists/1981 Harbour Songs/01 Rui Prado - Salt.m4a
    Unsorted/
    Playlists/Driving to Porto.json
    .qaudio/
      README.txt                       what this folder is, for whoever finds it
      purpose.yaml  vault.yaml         the purpose; the settings
      names.yaml                       which spellings are one
      data/qaudio.db                   the database
      listening.json                   added, plays and stars, as another program told them
      plays/2026.jsonl                 what was played when, with the service
      found/  about/  templates/       answers of the sources; texts without a folder; own templates
      covers/  page/  logs/
  Old Time Radio/                      a vault
    The Harbour Watch/
      about.md  show.jpg
      1942/1942-06-17 The Last Boat.mp3
```

The database is SQLite, with the tables' names and versions kept as in qfoto:

| Table | Holds |
|---|---|
| `cx_vault`, `cx_import`, `cx_scan_history` | the vault, what came in when and from where |
| `cx_recording` | one row for each file: path, both fingerprints, format, length, loudness, title, numbers, dates, state |
| `cx_name`, `cx_spelling` | everyone and every show; the other ways a name is written |
| `cx_credit` | who did what on which recording, in which order |
| `cx_release` | albums: name, artist, year, kind, cover |
| `cx_genre`, `cx_recording_genre`, `cx_lyrics` | genres and words |
| `cx_value_source`, `cx_value_conflict` | which tag a value is from, and what disagreed |
| `cx_playlist`, `cx_playlist_entry` | the playlists, and which entries were found |
| `cx_about` | the fields and text of each `about.md` |
| `cx_listening`, `cx_play` | added, plays, stars, last played; each play from now on |

**The files are the truth.** The database can be deleted: the audio files, `about.md`, the playlists and the readable files in
`.qaudio/` bring everything back.

**A playlist** is JSPF, `{"playlist": {"title", "creator", "annotation", "track": [{"title", "creator", "album", "duration",
"location", "identifier"}]}}`. qaudio finds a song by the fingerprint in `identifier`, else by `location`, else by title and
artist, with the album deciding between several. What it adds itself, such as the query of a playlist that keeps itself up to
date, is under `extension`, as the format provides.

### Key flows

**Import:** `qaudio import <folder> --to <Library>/<Vault> [--purpose spoken] [--move | --in-place]` → look at the source and say
what would happen → on the workers: read, fingerprint, copy or convert, check → on one thread: rows, removing originals when
moving → names, covers, index, page: **one can listen** → loudness and look-ups, which may be stopped and go on next time →
summary and log.

**Scan:** compare files with the database → read again what changed, follow what moved, file what was unsorted → texts and
playlists → names, covers, index → loudness and look-ups for what is new → summary.

**Look up:** for each new artist, show and album: ask MusicBrainz, once a second → match (D25) → the other sources, several at a
time → `found/` → `about.md` and pictures → index. What is uncertain goes on *To check*.

**Listen:** open `index.html`, or `qaudio serve <Library>` → the page loads the index → choose, search, play.

**Rebuild:** a new database from the files alone; the old one is kept until it is complete.

## Requirements

### R1. A place of its own

- `tools/qaudio/`, installable by itself, its tests and strict types, `NOTICE`, README and licence.
- A workflow mirrors it to [tonyknight/qaudio](https://github.com/tonyknight/qaudio) as qfoto's does: fast-forward only, on pushes to
  `main`, `working` and, while it is built, the project's own branch. That repository is empty (2026-12-25), so there is no first
  commit to join to Caixa's history, as there was for qfoto; the first run fills it.
- The test of D3, for the modules shared with qfoto.

### R2. Made-up sounds

- **A small family** for the tests, made by a script: short tones and noises in every format of D12, with tags in ID3 (2.2, 2.3, 2.4
  and 1), MP4, FLAC and Vorbis; several artists, guests, a composer and conductor, an album of many artists, two discs, lyrics, covers
  inside and beside, MusicBrainz numbers, spellings of one name, missing and impossible values, a buyer's name, the same sound
  with other tags, a file that says it is protected; and radio episodes with dates in the tag, the title, the file's name, and none.
- **A very large vault** on demand: 100,000 recordings of 5,000 artists in the database and index, which share a few sound files.
- **Made-up sources:** a small service that answers as MusicBrainz and the others do, also slowly, wrongly, with "too many
  questions" and not at all. No test asks the real ones.
- Every artist, show, song and person is invented.

### R3. Purposes, the database and settings

- D7 to D10; the Schema and the Rules as documents; forward-only versions; one qaudio at a time.
- Where another program or qfoto keeps a library in the folder, nothing is written there without being asked.

### R4. Speed

At 100,000 recordings, measured as qfoto's are, in Chromium in the development container, and with the processor slowed six times:

| | Fast | Slowed six times |
|---|---|---|
| First artists on the screen, from the folder | 1 s | 3 s |
| The list after a change to the query | 0.1 s | 0.3 s |
| An artist's or album's page after a click | 0.1 s | 0.3 s |
| The sound after a click on a song | 0.2 s | 0.5 s |
| Longest pause in a scripted scroll | 0.05 s | 0.15 s |
| Silence between two songs of an album | 0.005 s | 0.02 s |

### R5. Taking audio in

- D11 to D19 and the Rules. Nothing in the source changes when copying. Stopped at any moment and run again, an import neither loses
  nor doubles a recording. `--dry-run` writes nothing.
- Every audio file ends as taken, skipped with a reason, or failed with an error. Files that are not audio are not mentioned.
- What the summary says is plain: what came in, what was converted and where its original is, what is protected, what has no artist or
  album.

### R6. Reading it

- Title, artists, album artist, album, guests, composer, conductor, players and their instruments, producer, genres, dates of the
  recording, release and first release, track and disc numbers, "of many artists", sorting names, lyrics, comment, language, label,
  MusicBrainz numbers, date of purchase; the source of each value, and what disagreed.
- Names are brought together by D21 and D22. One file that cannot be read never stops the others.

### R7. Covers and pictures

- The cover in the file, else `cover`, `folder` or `front` beside it, else a looked-up one; two sizes, each different picture kept once.
- An artist's picture is `artist.jpg`: looked up, or put there by the owner, whose own is never replaced. Without one: the covers of
  their albums, here or looked up, never that of a compilation (R9).

### R8. Keeping in step

- D18. A corrected tag, a renamed or moved file, a new or changed `about.md` or playlist is found by a scan. Nothing is forgotten when a
  disk is missing. A second scan with nothing changed writes nothing.

### R9. Looking things up

- D23 to D29. MusicBrainz is asked once a second at most, and qaudio waits when a source asks it to. Wikimedia's wikis are asked one
  question at a time, and pictures come two at a time, as its rules for programs say.
- It is never in the way: a source that is slow, refuses or is gone costs a text, never an import.
- Before the first look-up qaudio says in one line what is asked, of whom, and how to turn it off.
- `qaudio lookup` goes on where it stopped; `--check` goes through the list *To check*; `--again` asks anew, and keeps what the owner
  wrote.
- `qaudio lookup --missing`, and *What's missing* on the served page, say who has no photo or no text, each with one true reason and what
  can be done (agreed on 2026-12-27).
- Text comes in the language of the settings, else in English.
- A picture comes from Wikidata, else from the Wikipedia article, when it is free and its licence is known. Without one, a cover of theirs
  stands for an artist: of an album here, else of one that was looked up by their songs, else of someone else's album that they are on; and
  only then two letters. Never the cover of a compilation (asked for on 2026-12-27).

### R10. The page

- **On the left:** the vaults; for music, artists, albums, songs, genres, decades, playlists; for spoken word, shows, years, episodes,
  stations, playlists. Beside each, in bold orange figures (#fa9237; by day #a34c00, which
  can be read on the light panel) with nothing behind them, how many there are, and beside each playlist how many songs are on it
  (2026-12-28; the darker orange 2026-12-29).
  Letters to jump along a long list. Three columns side by side (genre, artist, album) as another way to browse.
- **In the middle:** what was chosen: artists as pictures, albums as covers, songs as a list that draws only what is on the screen, sorted
  by any column.
- **On the right:** the queue, which can be hidden: what comes next, moved and removed by hand or keys.
- **Below, always there:** cover, title and artist, each a link; play, back, next; the place in the song; shuffle, repeat, volume.
- **The first page** is a dashboard (2026-12-27): the range of years, how often anything was played and what never was, when something was
  last added, the kinds of files; what you were listening to; a bar for each year; top artists, albums and genres (shows, stations and
  genres for spoken word), by plays where these are known, else by how many there are; the songs played most; then what is new, and
  everyone. All of it leads to what it speaks of.
- Any name, year or genre is a link to what shares it.

### R11. An artist, an album, a show

- **Artist:** picture and text, facts, albums along the years, most played, albums of others they are on, who they played with, every
  credit by role.
- **Album:** the large cover, songs by disc with their lengths and guests, who played what, the text, how long it all is.
- **Show:** picture and text, years, episodes by date with what was heard, cast; play from the first, or go on.
- `Notes` stands on each, in the owner's words. Credit for text and pictures stands below them (D29).

### R12. Search

- The query above, with suggestions as in qfoto. While typing, artists or shows, albums, songs and playlists that match are shown first,
  in that order; Enter plays or opens the first.
- `year:1975-1979` is understood as `year:1975..1979`.

### R13. The player

- D32 and D15. Play a song, an album, an artist, a query, a playlist; play next, or last. Shuffle plays everything once before anything
  comes again. What was in the queue is there again when the page is opened again.
- **Keys:** Space to play and pause, ← → to go back and forward in the song, Shift with them for the previous and next, M for silence, S and R
  for shuffle and repeat, Q for the queue, / for the search, Escape to go back. The computer's own media keys and its display of
  what is playing.
- **For spoken word:** going on where each episode was stopped, 0.75 to 2 times the speed at the same pitch, 15 seconds back and 30
  forward, a mark when it was heard, and the show's next episode after it.
- A file that cannot be played says so and the next one starts.

### R14. Playlists

- JSPF files in `Playlists/`, found by a scan and by the service. What is not in the vault is named, not dropped, and is found once it
  is there.
- From the folder: a playlist made in the page stays in that browser, and **Save** gives the file to put in `Playlists/`.
- Songs are dragged from any list onto a playlist on the left, one or all that are chosen, or where a new one is made (2026-12-27).
- With the service: made, named, ordered, and removed there. A saved query is a playlist that keeps itself up to date.
- `.m3u` and `.m3u8` lists in an imported folder become playlists.

### R15. What you did with it

- `qaudio history <file>` reads the library file that Apple Music and iTunes export: added, plays, last played, stars and playlists,
  matched by the file's place, else by title, artist, album and length. The summary says how many were matched, and names the rest in the
  log. It is kept in `listening.json`.
- A **Years** view: what was added, and what of it was played most, year by year.
- With the service: stars can be given, and each song played to its half, or for four minutes, is written down with its time.

### R16. The service

- `qaudio serve` answers on this computer only, as qfoto's does, for one vault or a library, and serves nothing outside it.
  `--read-only` leaves out all writing. `qaudio serve --stop` ends it from any window (2026-12-29).
- It adds: playlists and stars, plays and places in episodes kept in the vault, writing `Notes`, answering *To check*, and exact joins
  between songs of an album; and a photo of an artist or a show, dropped onto them or chosen (agreed on 2026-12-27).

### R17. Several vaults

- One player over all vaults of a library; a search in one or in all; the queue, shuffle and "next" stay within the vault they came from.
- A vault taken out of the library opens by itself.

### R18. The command and the questions

- `qaudio` alone asks step by step: what to do, music or spoken word, which folder, where to, copy, move or where it lies. The commands
  are `import`, `scan`, `rebuild`, `lookup`, `history` and `serve`.
- Long jobs use every core but one, and say how far they are and how long they will take. MusicBrainz's pace is the one exception.

### R19. Every mode

- From the folder and served, in light and dark, by keyboard alone, with a screen reader's names for every control, and at the width of a
  small laptop. Current Chrome, Edge, Firefox and Safari; the last two by the maintainer, with the testing guide.
- Without scripts, `index.html` says what the folder is and how it is arranged.

### R20. Documentation

- qaudio's `README.md`; the note in `.qaudio/` for an heir; how to write a playlist by hand or with an assistant; how to write a template;
  "Using qaudio from another program"; Caixa's README and `Development.md`; a testing guide for a real library; the completion report.

## Acceptance criteria

- Importing the small family gives exactly the folders, names and rows its expected results list, on systems set to other languages.
- Every format of D12 is in the vault as the table says; what is kept as it is has the same bytes, and what became FLAC has the same samples.
- Every value of R6 is in its column, from each kind of tag.
- After every tag and cover of a file is changed, it has the same fingerprint, and its playlists, stars and link still work.
- After a copy the source is byte for byte what it was. After a move only what the vault holds byte for byte is gone from it. In a folder used
  where it lies, no audio file has changed or moved.
- An import stopped at each step in turn, then run again, ends as if it had not been stopped. The same import again takes in nothing.
- With the made-up sources: the right text and picture for every artist who can be told apart, none for the two who share a name, and a place
  on *To check* for them.
- An `about.md` whose text and one field the owner changed is the same after `lookup --again`, but for the other fields.
- After deleting the database and `rebuild`, everything is as before: lists, playlists, notes, stars, plays, texts.
- No request leaves the page, from the folder or served. With look-ups off, no request leaves the computer.
- The buyer's name and account are nowhere but in the files they came in.
- The query's test cases pass, and each result matches a separate count.
- The targets of R4 are met.
- A music and a spoken word vault play in one page, and going from one to the other does not stop the sound.
- An episode goes on where it was stopped, after the browser was closed.
- qaudio works in an environment without Caixa, Chattr and qfoto.
- The mirror's dry run is a fast-forward.
- The maintainer's own library of about 60 GB has come in, and the maintainer is satisfied with the speed, the names and the look-ups.

## Testing requirements

- **Per ticket:** its own tests, plus the suites of the code it touches, their independent parts side by side.
  - Python: `cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests`
  - Types: `cd tools/qaudio && python -m mypy` (strict from the first line)
  - Scripts without a browser: `node --test 'tools/qaudio/tests/page/*.test.mjs'`
  - The page in a browser: `node --test 'tools/qaudio/tests/browser/*.test.mjs'`, with Playwright's Chromium
- **Speed (R4):** a test of its own, marked slow, run in tickets 4, 5, 11 and 12 and at the end. It listens to what is played to
  measure the silence between songs.
- **Caixa's own suite** stays green; `tools/qaudio/tests` joins its `testpaths`.
- **Project verify command,** once at the end, and when the maintainer asks:
  `(cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy) && node --test
  'tools/qaudio/tests/page/*.test.mjs' 'tools/qaudio/tests/browser/*.test.mjs' && PYTHONUNBUFFERED=1 python -m pytest -q -p
  no:randomly`. Four older tests of Caixa about scans and PDFs fail in the development container; no other may.
- **Fixtures:** invented artists and made-up sounds only (R2).

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification passed (RED, then GREEN)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] The ticket's tests and the suites it touches pass; mypy shows no errors in qaudio
- [ ] For a ticket that changes the page: its browser tests pass, and its screenshots, light and dark, were looked at
- [ ] The author and committer are the maintainer; AI assistance is credited with a `Co-Authored-By` trailer
- [ ] No documentation only in an agent-specific location
- [ ] No real music, personal data, secrets or generated databases staged
- Commit message: `{ticket-id} {task-id}: {title}`
- **Branches:** tickets are committed on `2026-Istanbul/Phase1QAudio`, merged into `working` when the project is done; `main` is production
  only.

## Tasks Breakdown

Each item becomes a ticket, in this order. Each stage ends with something the maintainer can try.

**Stage 1. The player first**

1. **A place of its own:** the package, what it takes over from qfoto, the test that keeps both alike, tests, types, `NOTICE`, and the
   mirror (R1, D3).
2. **Made-up sounds:** the small family, and the very large vault (R2).
3. **Purposes, the database and settings,** with the Schema and the Rules (R3).
4. **The index and a bare player:** artists, albums, a list of songs, and playing, from the folder (D30 to D32).
5. **The speed trial:** lists, search, first sound, the join between songs, fast and slowed; tuned to R4. The other tickets go on meanwhile;
   the maintainer judges it with the real library.

**Stage 2. Taking audio in**

6. **What a file is:** its sound, fingerprint, protection, and all its tags (D4, D13, D19, R6).
7. **Import:** copy, move, where it lies; filing; duplicates; stopping and going on; the log (R5).
8. **Conversion and loudness** (D12, D15).
9. **Names brought together,** guests, `names.yaml` (D20 to D22).
10. **Covers, scan and rebuild** (R7, R8).

*Here the maintainer can bring in the real library, with a command, and play it.*

**Stage 3. The music pages**

11. **Browsing and search:** the left panel, the columns, the query and its suggestions, the address (R10, R12).
12. **The artist's and the album's page, and the whole player:** queue, keys, media keys, even volume (R11, R13).
13. **Playlists** (R14).
14. **What you did with it:** Apple Music's file, and the Years view (R15).

**Stage 4. Looking things up**

15. **The sources and the matching,** against made-up sources, then a short trial with the real ones (D23 to D25, R9).
16. **`about.md`, templates and pictures,** and the list *To check* (D26 to D29).

**Stage 5. Spoken word**

17. **Shows and episodes:** the second purpose, dates, the show's page, going on, speed (D17, R11, R13).
18. **Several vaults in one player** (R17).

**Stage 6. On its own feet**

19. **The service:** playlists, stars, notes, plays, places, exact joins (R16).
20. **The command and the questions** (R18), and what Caixa will use (D34 to D36).
21. **Every mode, end to end** (R19).
22. **Documentation, the testing guide and the completion report** (R20), then the maintainer's trial.

## Risks and assumptions

- **Tags are as good as they are.** A library that was never tagged is one long `Unsorted/`. This project is for tagged files.
- **Old radio has no agreed way of tagging.** D17 is a best guess until real files are seen: ten or twenty names of files from a real
  collection would settle more than any thought.
- **How much can be looked up** is not known. Well-known artists are well covered; local bands and most old shows are not. Pages must be
  good without a text or a picture.
- **The sources cannot be reached from the development container today.** For the short trial in ticket 15 the maintainer allows them in the
  environment's settings (`musicbrainz.org`, `coverartarchive.org`, `archive.org`, `www.wikidata.org`, `en.wikipedia.org`,
  `commons.wikimedia.org`, `upload.wikimedia.org`), or tries it on the Mac.
- **Pictures and covers belong to someone.** They are for the owner's own vault. Commons' licences allow passing them on with credit; covers have
  no such licence, so none is ever in the repository.
- **Two songs joined exactly** need both in memory as sound: about 100 MB for every five minutes of music. Songs over fifteen minutes are joined as from
  the folder.
- **Safari** cannot be tested in the container, and starts sound under stricter rules. It is the first thing to try on the Mac, in ticket 5.
- **Apple Music's file** is known from descriptions, not from a real one. It holds the number of plays and the last one, not each play.
- **Space.** A copy of a large library needs as much again. qaudio says how much before it begins, and offers to use the folder where it lies.
- **A folder that Apple Music keeps** changes under qaudio's hands. The next scan follows by the fingerprint.

## Open questions

The recommendations of the briefing were taken up here and approved with this file: look-ups by themselves (D24), texts and pictures beside
the music (D26), Apple Music's file (R15), `Show/Year/Date Title` (D17), vaults whole in themselves with one page above (D7).

Settled: the names a person will see (`Playlists`, `Unsorted`, `Various Artists`, `Undated`, and the file `about.md`), approved
with this file; and the tool's name *qaudio*, whose repository the maintainer made on 2026-12-25.

Later, when they are reached:

- A write token for the qaudio repository, kept in Caixa as the secret `QAUDIO_MIRROR_TOKEN`, as for qfoto. It is needed from ticket 1 on
  for the mirror to run; nothing else waits for it.
- The name of the second project.

## Trials behind these Requirements (2026-12-25)

In the development container (4 cores), with sounds made for it:

| Tried | Found |
|---|---|
| One file with every tag, read by both readers | tinytag: two artists as two, players with their instruments, lyrics, cover, numbers. exiftool: the artists as one text with `/`. tinytag leaves out stars kept in an MP3. A buyer's name was not tried |
| 600 files | tinytag 0.07 s, exiftool 1.6 s |
| Changing every tag and the cover of an MP3 | the sound's fingerprint stays the same |
| An unbroken tone cut in two, the second started when the first ended | 9 to 19 ms of silence (MP3, AAC, FLAC) |
| The same, started 12 ms before the end | under 0.2 ms, with a short overlap |
| The same, both decoded first (needs the service) | none |
| Loudness of a four-minute song | 1.1 s on one core: 10,000 songs in about 20 minutes on nine |
| Conversion of a four-minute song | to FLAC 1.4 s, to AAC 7 s |
