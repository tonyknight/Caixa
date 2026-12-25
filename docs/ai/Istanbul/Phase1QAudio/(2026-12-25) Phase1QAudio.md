---
hierarchy:
- Istanbul
- Phase1QAudio
last_reviewed: 2026-12-25
focus: "qaudio, an open source tool for the music and spoken word people keep: files them into vaults, each with a purpose of its own, and makes pages to search, read about and play them, with nothing running; it runs on its own, and Caixa will call it, as it calls qfoto for photos"
---

# Project

## Background

Caixa is a free, open source container for a person's life's work. **qfoto** showed how one kind of it can
be done well: a tool that is useful on its own, does one thing, keeps everything in ordinary files, opens
with nothing running, and becomes part of Caixa afterwards.

This project does the same for what people **listen to**. Music is played for a whole life, and children
will be nostalgic for what their parents played. A second kind is **spoken word**: Old Time Radio and other
old broadcasts, which people have collected for as long.

Both are the same thing to a computer: audio files in folders, with tags that say what they are. Taking them
in, reading the tags, searching, making pages and playing are the same work. What differs is what stands in
the centre: an artist, or a show. So this is **one tool, qaudio**, not two.

### Decisions made with the maintainer (2026-12-25)

- **One tool for music and spoken word**, with the working name **qaudio**. It takes the place of the two
  that were first thought of, one for each.
- **Vaults.** A person can have several, each with a purpose of its own, all on the same infrastructure.
- **It works on its own first, then in Caixa**: two projects, as with qfoto. This one is qaudio on its own.
- **It opens with nothing running**: the library is in static HTML pages. A service makes it better, and is
  never needed to listen.
- **Music is centred on the artist**, and everything is highly searchable.
- **Playlists are JSON files.**
- **Only the most basic, standard formats, which play in every browser**, are kept in a vault.
- **Music is filed as `Artist/Year Album/01 Title`.**
- **qaudio looks things up**: basic information about the artist and the album, and pictures of artists. What
  it finds is written into a structured Markdown template, which an HTML template shows.
- **The look is Nord**, as in the rest of the box.
- **The first real trial** is a music library of about 60 GB, without copy protection.

What follows was proposed on that ground. Where it goes further than these decisions, it is listed under
*Still to be settled*.

## Vaults

A **vault** is a folder with audio files, a purpose, and everything qaudio knows about them. The purpose
decides what stands in the centre; the rest is shared.

| | Music | Spoken word |
|---|---|---|
| In the centre | the artist | the show |
| Its parts | albums, with their songs | years or seasons, with their episodes |
| Order | year of release, then track number | date of the broadcast |
| Filed as | `Artist/Year Album/01 Title` | `Show/Year/Date Title` (proposed) |
| People | artists, guests, composers, conductors | hosts, cast, writers; the station or network |
| Playing | on and on, no gap between songs, even volume, shuffle | goes on where you stopped; faster or slower; back 15 seconds; a mark for what was heard |
| Looked up | the artist and the album | the show |

- **A purpose is a description, not a program**: a small readable file that says what stands in the centre,
  how to file, and which template to use. Two come with qaudio. A later one (audiobooks, sermons, a family's own
  recordings) is a new description.
- **A vault is whole in itself.** It can be moved, copied to a disk or given to one child, and still opens.
- **Several vaults, one player.** They stand side by side in the left panel. A search looks in one or in all.
  The music does not stop when you go from one to the other, and shuffle never puts a radio play between songs.

## Taking audio in

- **Copied by default, moved if you choose**, as in qfoto. A folder that is already well kept can also be used
  where it lies: nothing in it is moved or renamed.
- **Formats.** What every browser plays is kept exactly as it is. The rest is converted, and its original stays
  where it was:

  | Comes in as | In the vault | |
  |---|---|---|
  | MP3, AAC (`.m4a`), FLAC | the same file | not touched |
  | Apple Lossless, WAV, AIFF | FLAC | nothing is lost |
  | WMA, Ogg Vorbis, Opus and others | AAC, at a high quality | a little is lost, as in any such conversion |
  | copy-protected songs | nothing | cannot be played; they are listed and left |

  Ogg and Opus are in the third row because Safari plays them only since 2025 (version 18.4, or macOS 15.4).
- **The files are never altered.** What you correct or add is kept beside them, in files a person can read.
- **A recording is known by its sound, not by its tags.** The fingerprint is made of the audio alone. Correcting
  a tag, or a new cover, does not make it another song, and no playlist loses it.
- **Missing or untidy tags** are what most libraries have. The same artist written two ways, `Beatles, The`,
  songs with a guest in the artist's name, albums with many artists: qaudio brings together what is plainly
  the same, asks where it is not sure, and shows what has no artist or album so that it can be put right.

## Looking things up

Tags say who made a song and what the album is called. They rarely say who the artist was, and hardly ever
have a picture. qaudio looks that up once and keeps it in the vault, so it is there without a network, and
in fifty years.

**Where from.** Open services made for programs to ask, not web pages taken apart, so that it goes on working
and may be kept and passed on:

- **MusicBrainz**, for facts: who, when, where, members, albums, dates, labels. Most of it is in the public
  domain.
- **Wikipedia and Wikidata**, for the text. It is under CC BY-SA: it may be kept, with its source named.
- **Wikimedia Commons**, for pictures of artists. Each has its own licence and author, which are kept with it.
- **Cover Art Archive**, for covers the files do not have.

For old radio, Wikipedia knows the well-known shows. How many of the lesser ones, and whether another source
helps, is for a trial to find out.

**What is written.** One Markdown file for each artist, album or show: facts at the top, in named fields that a
program can use, then text that a person can read. An example, with an artist who does not exist:

```markdown
---
kind: artist
name: The Paper Lanterns
sort: Paper Lanterns, The
type: group
from: Lisbon, Portugal
active: 1974–1989
members:
- Ana Duarte (voice, 1974–1989)
- Rui Prado (guitar, 1974–1982)
genres: [folk, rock]
picture: artist.jpg
picture_credit: "Photo: J. Example, CC BY-SA 4.0, Wikimedia Commons"
links:
  musicbrainz: https://musicbrainz.org/artist/…
  wikipedia: https://en.wikipedia.org/wiki/…
looked_up: 2026-12-25
---

## About

The Paper Lanterns were a Portuguese folk rock group formed in Lisbon in 1974…

*From Wikipedia, CC BY-SA 4.0.*

## Notes

We saw them in Porto in 1981, the night before Marta was born.
```

An album has its own fields (artist, year, label, producer, who played what), and so does a show (network, years
on the air, host, cast, sponsor, number of episodes). The fields of each kind are in a template that comes with
the vault's purpose.

**The page** is an HTML template filled from this file. Change the file, scan, and the page follows. Any editor
opens these files, and programs for Markdown notes read the fields at the top too.

**Rules**

1. **What you write is yours.** `Notes` is never touched. A field or text that you changed is not overwritten by a
   later look-up.
2. **Unsure means asking.** Two artists can share a name. The albums in your vault, and the MusicBrainz numbers
   some files already have, decide. When they do not, nothing is written, and the name waits in a list for you. A
   wrong life story is worse than none.
3. **Everything says where it is from**, on the page too.
4. **Only names are sent**: of artists, albums and shows, one after another. No file, and nothing about you. The
   service that is asked can see which names one computer asks for. It can be switched off.
5. **It never holds you up.** MusicBrainz allows about one question a second, so a thousand albums take around half
   an hour. It runs after the import, while you can already listen; stopped, it goes on from there next time.

## The pages: what matters most

1. **Fast**, as in qfoto: the list, the search and the first sound feel immediate, also in a very large vault.
2. **The music never stops.** One page holds everything, so browsing and searching go on while it plays.
3. **The artist's page**: picture and text, albums along the years, the songs you play most, the albums of others
   they appear on, and who they played with. Composers, conductors and guests have pages too. For spoken word the
   show has this place: its years, its episodes by date, its cast.
4. **The album's page**: a large cover, songs with their lengths, who played what, the text.
5. **Narrowing down on the left**: vaults, artists, albums, genres, decades, playlists. For large libraries also
   three columns side by side: genre, artist, album.
6. **Search** with qfoto's language: words anywhere, or `artist:`, `album:`, `year:1975-1979`, `genre:jazz`,
   `with:`, `show:`. Lyrics are searched where the files have them.
7. **The player**: queue, next and back, shuffle, repeat, the keyboard, the media keys of the computer, and an even
   volume from song to song.

### Playlists

- One JSON file for each, in a folder you can see. The format is **JSPF**, an open one that exists for this, so
  other programs can read them too.
- Artist and title are enough. A person, a friend or an AI assistant can write one; qaudio finds the songs you
  have and names the ones you do not:

  ```json
  { "playlist": {
      "title": "Driving to Porto",
      "track": [
        { "creator": "The Paper Lanterns", "title": "Night Ferry" },
        { "creator": "Rui Prado", "title": "Salt" } ] } }
  ```
- A playlist can also be a **query** that keeps itself up to date, as qfoto's smart albums do.

### What works without the service

| | From the folder | With the service |
|---|---|---|
| Browse, search, read, play | yes | yes |
| Make a playlist | yes; the page gives you the file to put in the folder | saved for you |
| Live albums without a gap | nearly | yes |
| Where you stopped in an episode | remembered by that browser | remembered in the vault |
| Ratings, and what was played when, from now on | no | yes |
| Your notes about an artist | in any editor | in the page |

## What you did with it

Files say what a song is, not what it meant to you. Apple Music, and iTunes before it, know how often each song was
played, when it was added, its stars, and the playlists, and can write all that to a file. **It is proposed** that
qaudio reads this file when it is given one. "What did Dad play most?" and "what did he add in 2004?" are what a
family will ask, and they cannot be answered once that program is gone.

## Plan for both projects

Every stage ends with something the maintainer can open and try.

**Project 1: qaudio on its own** (this one)

| Stage | What it delivers |
|---|---|
| 1. The player first | A bare page over a very large made-up vault, from the folder: lists, search, the first sound, one song after another. Measured on a fast and a slowed computer. Settles the foundation. |
| 2. Taking audio in | Vaults and purposes; copy, move or use where it lies; formats; filing; duplicates; undo of a stopped import; the log. |
| 3. Reading it | Tags, covers, artists brought together, loudness; scan and rebuild. |
| 4. The music pages | Artists, albums, browsing, search, queue, playlists. |
| 5. Looking things up | The sources, the Markdown templates, pictures, the list of what needs an answer. |
| 6. Spoken word | The second purpose: shows, episodes by date, going on where you stopped, speed. |
| 7. On its own feet | The service, playlists and notes made in the page, the step-by-step questions, documentation, and the mirror to its own repository. |

**Project 2: qaudio in Caixa** (its name is the maintainer's to give)

- Importing from Caixa, the entry in the box's index, and the way back.
- **An artist does not become an identity.** People in photos are people you know; artists are mostly strangers, and
  thousands of them would fill the box. You mark the exceptions: a cousin's band, a tape someone made for you.
- The player opens in a tab of its own, so that it plays on while you look at photos.
- Later: what was added and played on the box's calendar, beside that day's photos; songs people sent you in
  messages, played from your own vault.

## Trials (2026-12-25)

A page opened from a folder, in Chromium on Linux, with sounds made for it:

| | |
|---|---|
| MP3, AAC, FLAC, WAV, Opus | play; jumping to a place works (tried with MP3, FLAC and Opus) |
| Apple Lossless | refused |
| The next song, made ready beforehand | is started at once; whether an ear hears a gap is not tried |
| Reading files with `fetch` | refused, as for qfoto: the page's data has to be in script files |
| Working on the sound in the page (Web Audio) | silent: from the folder, even volume must use the ordinary volume control, and a true join of two songs needs the service |
| Remembering something in the browser, and the media keys | are there |

Which browsers play what is from the caniuse data of that day: MP3, AAC and FLAC in all current ones; in Firefox, AAC
needs the system's own decoder, which Macs and Windows have. Not tried: Safari, Firefox, and a real library.

## Goals

- File music and spoken word into vaults made of ordinary files in ordinary folders.
- Show them as pages that open from the folder with nothing running, fast, searchable and good to listen with.
- Put the artist, or the show, in the centre: everything about them in one place, with a text and a picture.
- Keep what was looked up, the playlists and your own notes in files a person can read without qaudio.
- Do both kinds with one tool, so that a third is a small step.

## Non-goals

- Streaming services: qaudio plays the files you have.
- Removing copy protection, or copying CDs.
- Changing the tags in your files.
- Recognizing an unknown song by its sound.
- Playing on other devices, or for other people, over the network. As with qfoto, that is a project of its own.
- Caixa: the second project.

## Target users

- **Someone with a large, well-tagged library** who wants to keep it, search it and play it without a store or a
  subscription.
- **A collector of old radio** with thousands of episodes and no good way to follow a show from its first to its last.
- **A Caixa owner**, later, who wants them in the box.
- **An heir** who opens the folder years from now, perhaps with none of this software.

## User stories

- As someone with a library, I point qaudio at my music and get a vault that I can open and play in my browser.
- As a listener, I open an artist, read who they were, and play their albums in the order they were made.
- As a listener, I type `genre:jazz year:1955-1965` and press play.
- As a collector, I follow a show by the dates of its broadcasts, and go on tonight where I stopped yesterday.
- As someone who makes playlists, I write one by hand, or ask an assistant for it, and qaudio plays what I have.
- As a parent, I write beside an album what it meant to me.
- As an heir, I open the folder, with no software, hear what my father played, and read what he wrote.

## Constraints

- qaudio runs without Caixa and never depends on it. Caixa comes in the second project.
- Nothing is needed to listen but a browser and the folder.
- A look-up service may change, limit or refuse. Nothing but the text and pictures depends on it, and what was found
  stays.
- MusicBrainz's limit is the one exception to "never wait on the network one item at a time". Everything else that is
  long (copying, converting, measuring loudness) uses every core but one.
- Converting and measuring need FFmpeg; reading tags needs exiftool or a reader whose licence allows it. The best-known
  one for Python, mutagen, is GPL; qfoto is MIT, and qaudio is proposed to be.
- Caixa already uses the word *vault* for Obsidian's. Where both are spoken of, this one is an *audio vault*.
- About a third of qfoto's Python code has nothing to do with photos (copying safely, workers, locks, settings, the
  questions, serving). It is used again, not written again.
- Synthetic data only in the repository: made-up sounds, artists and shows, and a made-up look-up service for the tests.

## Success criteria

- A vault of 100,000 recordings opens from the folder, and finding and playing one feels immediate, on the measures in
  the Requirements.
- The library of the first trial comes in with nothing lost, and its artists have the right text and picture, or none.
- A music vault and a spoken word vault stand side by side in one player.
- Everything can be rebuilt from the files alone, with playlists, notes and looked-up texts.
- The maintainer would rather listen here than where the music was.

## Still to be settled

With the maintainer, before the Requirements:

1. **The name.** *qaudio* is free on PyPI, and no audio product of that name was found. (Qt, a toolkit for programmers, has
   parts called QAudio.) Trademarks were not searched.
2. **Look-ups by themselves?** Recommended: yes, after each import, with a switch to turn them off, as for qfoto's maps.
3. **Where the looked-up files stand.** Recommended: beside the music, as `about.md` and `artist.jpg` in the artist's folder,
   and `about.md` and `cover.jpg` in the album's. A folder that is copied to a friend takes them along. For a library used where
   it lies, they are kept in qaudio's own hidden folder.
4. **What you did with it** (Apple Music's file): recommended, in stage 3.
5. **Filing spoken word** as `Show/Year/Date Title`, and what to do with episodes that have no date.
6. **How the vaults stand together.** Recommended: each is whole in itself, and a page above them shows all.

In the Requirements: how qaudio and qfoto share code, which tag reader, the hidden folder, the database, and the speed targets.
