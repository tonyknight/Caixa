---
hierarchy:
- Istanbul
- QVideo
last_reviewed: 2026-12-29
focus: "qvideo: from folders of music videos and home videos to vaults with pages to find and watch them, on its own and in Caixa, where the tags of home videos lead to identities"
---


# QVideo Requirements

**Approved by the maintainer on 2026-12-29.** Decisions marked **(M)** are the maintainer's own words; the others were proposed and
approved with this file.

## Overview

qvideo takes in folders of video files and makes vaults that last: the files as they are, in ordinary folders, everything known
about them in a readable database beside them, and one page to find and watch them, which opens from the folder with nothing
running. A vault has a purpose: **entertainment**, such as music videos, with the artist in the centre, or **home videos**, with the
day and the people in the centre.

This one project (M) has two parts. The first builds qvideo on its own, in `tools/qvideo/`, mirrored to its own repository as
qfoto and qaudio are. The second puts it into Caixa, brings the people tagged in home videos to the box's identities, and moves the
videos out of the photo library.

Two companions are written in ticket 3, and are part of these Requirements. They are kept in `tools/qvideo/docs/`:

- `(2026-12-29) qvideo Schema.md` ("the Schema"): the database, and which field of a file each value comes from;
- `(2026-12-29) qvideo Rules.md` ("the Rules"): folders, how names are read, fingerprints, dates, duplicates, tags, scans, stills.

Where this file and a companion differ, this file wins.

## Goals

- Turn folders of videos into vaults, safely, without changing a file or its name.
- Read what the names of the files say, first of all, and then what is written inside them.
- Give pages that are quick to find something in, and pleasant to watch from.
- Put everything of an artist in one place, and everything of a person or a day.
- Bring the people tagged in home videos to the identities of a box, and nobody else.
- Leave the photo library with pictures only, and lose nothing on the way.

## Non-goals

In this version:

- A map of home videos. Where one was taken is kept in the database, so that a map can come later.
- Showing subtitles. A subtitle file beside a video comes along with it.
- Playing on other devices, or for other people, over the network.
- Playlists that reach over several vaults.
- Importing from qvideo's own page: it is a command, and a screen in Caixa.

Not at all:

- Converting, cutting, joining, editing or renaming videos, or changing what is written in them (M).
- Series, seasons, episodes and feature films (M): nothing is made for them. A long video is not refused.
- Recognizing faces or voices, or guessing who is in a video.
- Streaming services, downloading videos, or removing copy protection.

## Architecture

### Decisions

**The tool**

- **D1. A Python package with a command, `qvideo`,** in `tools/qvideo/`: Python 3.10 or newer, MIT. It never imports Caixa, Chattr,
  qfoto or qaudio.
- **D2. The page is plain HTML, CSS and JavaScript, with no build step.** Nord, light and dark, following the computer.
- **D3. qaudio is where it starts:** vaults and purposes, the lock, the log, the database's versions, workers, safe copying, names brought
  together, looking up, playlists, the search and its language, the panels, serving, `--stop`, the questions. From qfoto come exiftool and the
  dates of videos. Each tool carries its own copy, so that each can be installed alone. The test that keeps qfoto's and
  qaudio's copies alike is widened to all three.
- **D4. What a file is comes from FFmpeg's reader** (kind, picture, sound, length, size), and what is written in it from **exiftool**, as in
  qfoto: date, people, keywords, place, camera, title. FFmpeg is needed. exiftool is needed for home videos.
- **D5. What it installs is compatible with MIT:** Pillow, PyYAML and markdown-it-py, as qaudio's.

**Vaults**

- **D6. A library is a folder with vaults in it,** each whole in itself with its own page, and one more page above that shows all of them, as in
  qaudio. qvideo's own folder is `.qvideo/`.
- **D7. Two purposes come with it,** `entertainment` and `home`, each a readable `purpose.yaml` as in qaudio:

  | | Entertainment | Home videos |
  |---|---|---|
  | In the centre | the artist | the day |
  | Ways in | artists, titles, decades, genres, playlists | years and days, people, subjects, playlists |
  | Order | year, then title | date and time |
  | Filed as | `Artist/<its own name>` | `Year/<its own name>` |
  | Too little is known | `Unsorted/` | `Undated/` |
  | Asked of the network | texts and pictures of artists | nothing |
  | Playing | the next one follows | the next one of the day follows |

- **D8. What is said of names in one purpose never applies to the other.** An artist is never a person of the box (M). A person in a home
  video is never looked up anywhere.

**The files**

- **D9. A file is taken in as it is** (M): byte for byte, with its own ending, whatever is in it. Copied by default, moved if chosen, or used where it
  lies, with the safeguards of the other two: an original goes only after its copy is checked and recorded.
- **D10. A file keeps its name** (M). qvideo only chooses the folder. The one exception is a folder that has a different video of that very name
  already: then ` 2` is put before the ending, and the summary says so.
- **D11. A video is known by its picture and sound.** For MP4 and MOV its fingerprint is made of the data alone, without what is written around
  it, so that a corrected date or tag does not make it another; for every other kind it is that of the whole file. The Rules say exactly which bytes.
- **D12. The same video twice is taken once,** and the summary says so. If the second one's name has a tag that the first one's lacks, the summary names
  both, for the owner to rename: nothing is decided for them.
- **D13. What lies beside it under the same name comes along:** a picture, an XMP file, subtitles.
- **D14. Not every video plays in every browser,** as nothing is converted. qvideo knows from what is inside which do:

  | Inside | Plays |
  |---|---|
  | H.264 with AAC or MP3, in `.mp4`, `.m4v`, `.mov`; VP9 and AV1 in `.webm` | in every current browser: found so in Chromium in ticket 5, in Safari and Firefox still to be tried |
  | H.265, which phones record | in Safari; elsewhere where the computer has what it needs |
  | the same in `.mkv`; H.264 with 10 bits or 4:2:2, as some cameras write it | in some (ticket 5: in Chromium) |
  | DV, MPEG-2, old AVI, WMV and the like | in none, or not to be relied on |

  All of them have their still, their day and their names, and are found like any other. The page tries; when it cannot, it says so in one
  sentence. With the service, **Open in this computer's player** opens the file there. In a queue such a video is passed over, with a note.
- **D15. Copy-protected videos** are not taken, and are named in the summary. What a shop wrote about the buyer into a file is never put into the
  database, the page or the log.

**Reading a name: entertainment**

- **D16. `[Artist] [Title] [Year]`** (M). The first bracket is the artist, the second the title, even when it is a number, and a later one with
  four digits the year. Any further one is a note, such as `[Live]`, and is shown behind the title. `Artist - Title (Year)` is understood too.
- **D17. When the name does not say it,** the tags in the file count, then the name of the folder it came from for the artist. A year is never
  taken from the date of the file. What has no artist goes to `Unsorted/`.
- **D18. Artists are brought together as in qaudio:** the same but for capitals, accents, signs, or `The` in front or behind. Guests are recognized by `feat.`,
  `ft.` and `featuring`. A name with `&`, `,` or `/` is never cut apart. What is only probably one waits in a list, and the answers are in `.qvideo/names.yaml`.

**Reading a name: home videos**

- **D19. `(YYYY-MM-DD) HH-MM-SS [Tag Name]`** (M). Each part may be missing, and the date may be only a year, or a year and month.
  **A tag stands in square brackets or in parentheses** (M), and there may be several. What stands outside of them, behind the date, is the title.
- **D20. What is made only of digits is no tag,** whichever brackets it is in: not a date, not a year, and not the `[042]` that qfoto writes for a part of a
  second.
- **D21. The date** is the one in the name; else the one a camera or phone wrote into the file, read as qfoto does, with its time zone; else the year of
  the folder it came from, such as `1994/`. When that folder names an earlier year than the file does, the folder is right: a tape has the day on which
  it was copied written into it. The date on which a file was last changed never counts.
- **D22. What a program wrote into the file counts as well:** people, keywords, title and caption, by the rules of qfoto.

**People and subjects**

- **D23. A tag is a person or a subject** (M), such as an event or a place. One in a field meant for people is a person, and a keyword is a subject. Only a tag
  in a file's name can be either, and is asked about **once**. Until it is answered it is shown and found as a tag.
- **D24. The answers are in `.qvideo/tags.yaml`,** which may be written by hand: who is a person, what is a subject, and which spellings are one.
- **D25. Tags are added in the file's name by the owner** (M), in any program. The next scan finds them. The page never changes a file's name.

**Pictures and sound**

- **D26. Every video has a still:** the picture beside it; else one from the video itself, not from its first moment, and not one that is black or
  of a single colour. A small strip of ten more is shown when the pointer moves over it, and along the line of the player.
- **D27. Even volume** for entertainment, measured once and played as in qaudio. Home videos are played as they are.

**The page**

- **D28. One page, one index** loaded once and searched in the browser, in script files, as in the other two. Browsing changes what is shown and the
  address. What is playing goes on in a small window in the corner while one looks further.
- **D29. The lasting link:** `index.html#video=<fingerprint>`, and `#artist=…`, `#day=…`, `#person=…`, `#subject=…`.

**In Caixa**

- **D30. `Video/` is a qvideo library** (M), beside `Photos/` and `Audio/`, with any number of vaults. `Video/index.html` is there from the first one on.
- **D31. Caixa uses only what qvideo promises:** `qvideo.commands` and the files described in "Using qvideo from another program", as with the other two. The facts
  are kept once, in the vaults.
- **D32. An importer named Video,** pointed at a folder. A qvideo vault comes in whole, by its own name and purpose. For a plain folder Caixa asks:
  entertainment or home videos, and into which vault. It suggests **Music Videos** and **Home Videos** as names, which can be changed.
- **D33. The tags of home videos lead to identities** (M):
  - one that is an identity's name, or one of its other names, is matched by itself, the owner of the box included;
  - every other is listed once in **Names to match**, with how many videos have it and a still, to be answered: this person, a new person, or a subject;
  - a merge, a rename, or an identity deleted or set aside holds at the next import;
  - a person that a field in the file names (D23) becomes an identity by itself, as names in photos do.
- **D34. Caixa writes the people file** of the home videos, as it does for photos: one name for each identity, its other names, the link to its page, and
  the way back to the box. No file in a vault is renamed for it.
- **D35. On an identity's page** their videos stand beside their photos, and in their calendar, one entry for each day.
- **D36. In the left bar** a group **Video** with an entry for each vault. **On the dashboard** one card for all video with a graph of its years, as for audio, one source
  in *Across the years*, and the years at the top. **In the find box** artists, titles, people, subjects and days.
- **D37. An artist who is in the audio too** is linked from one player to the other, and what qaudio has found out about them is used instead of asking again.
- **D38. The player is served** by Caixa's server under a policy of its own, and read-only when Caixa is.
- **D39. Long jobs use Caixa's Workers setting,** every core but one unless changed. Looking up runs beside the other jobs.

**Out of the photo library**

- **D40. All videos move from the photo library to the home videos** (M). It is a step that the owner starts in Settings. It first says how many videos will move, how many clips of
  Live Photos stay, and which albums have videos in them. When there is no vault of home videos, one is made.
- **D41. The clip of a Live Photo stays with its photo** (M), and is not counted as a video. A clip belongs to a photo when the phone wrote the same mark into
  both; without a mark, when both had one name and one time and the clip lasts no more than four seconds. In doubt it is a video. In the
  gallery the photo has a small sign, and plays its clip when asked. This is so in qfoto on its own too.
- **D42. qfoto has a setting for videos** (M): used on its own it takes them in, as today, unless its owner switches that off. In a Caixa box it is off.
- **D43. What was known goes along:** date and time, people, keywords, captions, place, and so the link to an identity. An album keeps its photos, and
  its videos become a playlist of its name.
- **D44. On one disk the files are renamed into place,** which needs no room. Each is checked by its fingerprint. One that
  the home videos have already, byte for byte, is taken out of the photo library, and what is said beforehand names how many. Stopped at any moment, the step goes on from there. It cannot be
  undone with a click, and says so before it begins. The undo of an earlier photo import no longer has to do with these videos.
- **D45. From then on, a folder with photos and videos** goes in through one import: the photos to `Photos/`, the videos to `Video/`. The preview and
  the summary name both, and one undo takes both out.

### The query

The language of the other two. Words and `field:value` pairs; a video must match them all; `-` in front means not, a comma means either.

| Write | To find |
|---|---|
| `ferry` | the word in a title, an artist, a tag or a caption |
| `artist:"The Paper Lanterns"` | their videos, by any spelling, also as a guest |
| `with:"Ana Cruz"` | home videos in which she is tagged, by any of her names |
| `tag:"Lake House"` | a tag, whether a person, a subject, or not answered yet |
| `year:1981`, `year:1998..2006`, `date:2004-07` | when it was released or taken |
| `length:..5:00`, `format:mov`, `plays:0`, `stars:4..` | how long, which kind of file, what you did with it |
| `browser:no` | what not every browser plays |
| `playlist:"Summer"` | what is in a playlist |
| `missing:date` | without a `date`, `artist`, `title`, `year`, `tag` |

### Components

In `tools/qvideo/src/qvideo/`. Those marked * begin as qaudio's, those marked † as qfoto's.

| Part | What it does |
|---|---|
| `schema`*, `database`*, `lock`*, `log`*, `config`*, `files`*, `parallel`* | The tables and their versions, one qvideo at a time, the log, the settings, the workers |
| `purposes`*, `vault`*, `library`* | What a vault is for; its folders and state; the vaults of a library |
| `film` | What is inside a file, its fingerprint, which browsers play it, whether it is protected |
| `exiftool`†, `metadata`†, `nested`† | What is written in a file; which of its tags are people |
| `called` | Reading the names of files: artist, title, year; date, time, tags |
| `dates`†, `names`*, `tags` | Dates; spellings of artists; people and subjects, and `tags.yaml` |
| `importer`*, `filing`*, `whole`*, `undo`* | Taking files in, their folders, a vault brought elsewhere whole, taking an import out |
| `scan`*, `rebuild`* | Keeping in step; making the database again |
| `stills`, `loudness`* | The still and the strip; even volume |
| `lookup/`*, `about`*, `describe`* | Texts and pictures of artists |
| `playlists`*, `listening`* | JSPF files; stars and plays |
| `index`*, `pages`*, `serve`*, `running`*, `commands`*, `cli`*, `interview`* | The page's data, the service and its end, the Python calls, the command, the questions |
| `page/` | The page: `query`*, `search`*, `panel`*, `queue`*, `artists`*, `days`, `people`, `player` |

In Caixa: `caixa/video/` (in the manner of `caixa/audio/`), `caixa/collectors/video.py`, and changes to `caixa/photos/`, the people and Names to match. In qfoto: the
setting, the clips, and giving videos away.

### Data model

```text
<Box>/Video/                           a library
  index.html                           all the vaults in one page
  .qvideo/                             the page's scripts, and which vaults there are
  Music Videos/                        a vault: entertainment
    index.html
    The Paper Lanterns/
      about.md  artist.jpg
      [The Paper Lanterns] [Night Ferry] [1981].mp4
    Unsorted/
    Playlists/Driving to Porto.json
    .qvideo/
  Home Videos/                         a vault: home videos
    index.html
    2004/
      (2004-07-04) 18-30-05 [Ana Cruz].mp4
      (2004-07-04) [Rui Prado] [Lake House] The boat.avi
    2023/IMG_1234.MOV
    Undated/
    .qvideo/
      README.txt                       what this folder is, for whoever finds it
      purpose.yaml  vault.yaml         the purpose; the settings
      tags.yaml  names.yaml            people and subjects; spellings of artists
      people.json                      written by Caixa: identities, their pages, the way back
      data/qvideo.db                   the database
      stills/  page/  logs/
      listening.json  plays/           stars; what was played when
```

| Table | Holds |
|---|---|
| `cx_vault`, `cx_import`, `cx_scan_history` | the vault, what came in when and from where |
| `cx_video` | one row for each file: path, both fingerprints, kind, length, size, title, note, date and how exact it is, place, camera, state |
| `cx_name`, `cx_spelling`, `cx_credit` | artists, the ways they are written, and who is on which video |
| `cx_tag`, `cx_video_tag` | tags: person, subject or not answered; which video has which, and from where |
| `cx_genre`, `cx_video_genre` | genres, for entertainment |
| `cx_value_source`, `cx_value_conflict` | where a value is from, and what disagreed |
| `cx_playlist`, `cx_playlist_entry`, `cx_about`, `cx_listening`, `cx_play` | as in qaudio |

**The files are the truth.** The database can be deleted: the videos and the readable files bring everything back.

**Caixa's database** gets one migration: found names have a source for the tags of videos, and a tag can be answered *a subject*. **qfoto's** gets one: a clip
belongs to a photo.

### Key flows

- **Import:** `qvideo import <folder> --to <Library>/<Vault> [--purpose home] [--move | --in-place]` → look and say what would happen → on the workers: read,
  fingerprint, copy, check → on one thread: rows, removing originals when moving → names, index, page: **one can watch** → stills, loudness, looking up, which may be
  stopped and go on next time → summary and log.
- **Scan:** compare the files with the database → follow what was renamed or moved, read again what changed → tags, index, stills.
- **Tag:** rename a file → scan → *person or subject?* once → found everywhere.
- **In Caixa:** Import ▸ Video ▸ a folder → preview → run → tags to identities → Names to match → pages.
- **Out of the photo library:** Settings ▸ Photos ▸ *Move the videos to Video* → what would go → move, check → names, albums → both galleries and the box's pages.

## Requirements

### Part one: qvideo on its own

- **R1. A place of its own.** `tools/qvideo/`, installable by itself, with tests, strict types, `NOTICE`, README and licence. A workflow mirrors it to
  `tonyknight/qvideo`, fast-forward only, on pushes to `main`, `working` and, while it is built, `2026-Istanbul/QVideo`.
- **R2. Made-up videos.** A small family made by a script: a few seconds each, in every row of D14; names in every form of D16 and D19, and names that try to mislead;
  dates in the name, in the file, both and neither, with and without a time zone; tags of people and keywords in XMP; a Live Photo and its clip; a black beginning; a file that is
  broken, and one that says it is protected. And, on demand, a very large library: 50,000 videos in each of two vaults, which share a few files. Every artist and person
  is invented. No test asks the real sources.
- **R3. Speed,** at 50,000 videos in a vault, measured as the other two are, in the development container, and with the processor slowed six times:

  | | Fast | Slowed six times |
  |---|---|---|
  | First stills on the screen, from the folder | 1 s | 3 s |
  | The list after a change to the query | 0.1 s | 0.3 s |
  | An artist, a day or a person after a click | 0.1 s | 0.3 s |
  | The first moving picture after a click | 0.3 s | 1 s |
  | Longest pause in a scripted scroll | 0.05 s | 0.15 s |

- **R4. Taking in.** D9 to D15. Every video ends as taken, there already, left with a reason, or failed with an error, and the summary says so plainly. It says beforehand how much
  room is needed and how much there is. Nothing in the source changes when copying. Stopped at any moment and run again, nothing is lost or doubled.
- **R5. Reading.** D16 to D25. Where the name and the file disagree, the name counts, and what disagreed is kept.
- **R6. Stills.** D26. Drawn on every core but one, after one can already watch. What cannot be decoded gets a plain tile with its name.
- **R7. Keeping in step.** A file that was renamed, moved, added or taken away is found by a scan. A new name with other tags moves nothing. What waits in `Unsorted/` or
  `Undated/` is filed once its name says enough, as in the other two. Nothing is forgotten when a disk is missing. A second scan writes nothing.
- **R8. Entertainment.** The first page is a dashboard as in qaudio. Artists as pictures; an artist's page with their text, their videos by year, and those where they are a guest; play all of
  it in that order. Texts and pictures as in qaudio, for artists only: the right one or none.
- **R9. Home videos.** The first page has the years, the days of this date in other years, who is in most of them, and what is new. A year shows its days, a day its videos in
  order. A person and a subject have a page each, by year. *What needs an answer* lists new tags, and what has no date.
- **R10. Search** with the query above, and suggestions while typing.
- **R11. The player.** Play and pause, a line with small pictures, volume, speed from 0.5 to 2, full screen, the small window, the next and the one before, the queue, shuffle and repeat. Keys as
  in qaudio, and F for full screen. A video longer than ten minutes goes on where it was left. A file of several gigabytes can be jumped in, also served.
- **R12. Playlists** as in qaudio, one kind of file: made in the page, by hand or by an assistant, videos dragged onto them, saved by the service. Stars and plays too.
- **R13. The service.** `qvideo serve` and `qvideo serve --stop`, on this computer only, `--read-only` without any writing. It keeps playlists, stars, plays, places, the answers to
  *person or subject*, and pictures of artists; and it opens a video of the vault, and nothing else, in the computer's own player.
- **R14. Several vaults** in one page. Search in one or in all. The queue and shuffle never mix entertainment with home videos.
- **R15. The command and the questions.** `qvideo` alone asks step by step. The commands are `import`, `scan`, `rebuild`, `lookup`, `tags` and `serve`.
- **R16. Every mode.** From the folder and served, light and dark, by keyboard alone, with a screen reader's names, at the width of a small laptop. Current Chrome and Edge in the
  container; Safari and Firefox by the maintainer, with the testing guide.

### Part two: in Caixa

- **R17. Import from Caixa's window** with a preview, progress, cancelling and undo. A vault arrives with everything in it. An import again adds only what is new.
- **R18. Identities.** D33 and D34. No artist becomes one, and none is matched to one, also when they have the same name. One person has one page, whether the name came from a
  message, a photo or a video.
- **R19. The box's pages.** D35 to D37. Every link works from the folder and served, both ways. A box with video and nothing else is a whole box.
- **R20. Settings** list the vaults with scan, rebuild and look up. Reset leaves `Video/` as it is, as it does with `Audio/`.
- **R21. Out of the photo library.** D40 to D45. Nothing is lost: each video is in one of the two places at every moment, and what was known of it is known afterwards.
- **R22. qfoto on its own** goes on as before for whoever changes nothing, but for the clips of Live Photos (D41).
- **R23. Installing Caixa installs qvideo.** `caixa doctor` names it. FFmpeg is needed for its stills, and the preview says so when it is missing.
- **R24. Documentation.** qvideo's README; the note for an heir; how names are read, with examples; "Using qvideo from another program"; Caixa's README and `Development.md`; what changes in
  qfoto; a testing guide for real videos; the completion report.

## Acceptance criteria

- Importing the small family gives exactly the folders, names and rows its expected results list.
- Every file in a vault has the bytes and, but for D10's exception, the name of its original.
- Every form of name in D16 and D19 gives the artist, title, year, date, time and tags that a table of examples says, and no date, year or number becomes a tag.
- After a file is renamed and its date and tags are corrected, a scan knows it as the same video: its stars, plays and playlists are kept.
- A new tag is asked about once. After the answer, all its videos are found by `with:` or `tag:`, and it is never asked about again.
- A video that this browser cannot play says so, and opens in the computer's own player with the service.
- After deleting the database and `rebuild`, everything is as before.
- With a vault of home videos, no request leaves the computer.
- The targets of R3 are met.
- qvideo works in an environment without Caixa, Chattr, qfoto and qaudio.
- In a box with messages and photos of the synthetic family, the tag `Ana Cruz` leads to the identity that is there, a new one is listed with *this person, a new person, a subject*, a subject never
  becomes an identity, and the identities are the same before and after an import of entertainment.
- After the move, the photo library has no videos, every one of them is in the home videos with the same bytes, date and people, each Live Photo still plays its clip, and an import undone afterwards
  takes no video with it. Stopped at each step in turn and started again, it ends the same.
- From the folder with nothing running: index → video → a person → their page → a photo → back, without a broken link.
- The maintainer's own music videos and home videos have come in, and the maintainer is satisfied with the names, the speed and the player.

## Testing requirements

- **Per ticket:** its own tests and those of the code it touches, their independent parts side by side.
  - Python: `cd tools/qvideo && PYTHONUNBUFFERED=1 python -m pytest -q tests`
  - Types: `cd tools/qvideo && python -m mypy` (strict from the first line)
  - Scripts without a browser: `node --test 'tools/qvideo/tests/page/*.test.mjs'`
  - The page in a browser: `node --test 'tools/qvideo/tests/browser/*.test.mjs'`, with Playwright's Chromium
  - In Caixa: `PYTHONUNBUFFERED=1 python -m pytest -q <files>`; `pnpm --dir web exec vitest run <files>`; `python -m mypy --python-version 3.12 caixa` (no new errors)
  - In qfoto, for tickets 30 to 32: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`, and its gallery tests
- **Speed (R3):** a test of its own, marked slow, run in tickets 4, 5, 11 and 15 and at the end.
- **Project verify command,** once at the end of part one, and once at the end:
  `(cd tools/qvideo && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy) && node --test 'tools/qvideo/tests/page/*.test.mjs'
  'tools/qvideo/tests/browser/*.test.mjs' && PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && pnpm --dir web test`. Four older tests of Caixa about scans and
  PDFs fail in the development container; no other may.
- **Fixtures:** made-up videos, artists and people only.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification passed (RED, then GREEN)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] The ticket's tests and the suites it touches pass; mypy shows no new errors
- [ ] For a ticket that changes a page or a screen, its screenshots, light and dark, were looked at
- [ ] The built window is rebuilt and committed when `web/src` changed
- [ ] No documentation only in an agent-specific location
- [ ] No real videos, personal data, secrets or generated databases staged
- [ ] Committed with `bora dev commit`: one ticket to a commit, the maintainer its author, `Agent:` the last line
- **Branches:** tickets are committed on `2026-Istanbul/QVideo`, merged into `working` when the project is done; `main` is production only.

## Tasks Breakdown

Each item becomes a ticket, in this order. Each stage ends with something the maintainer can try.

**Stage 1. The player first**

1. **A place of its own:** the package, what it takes over, the test that keeps the copies alike, `NOTICE`, the mirror (R1, D1 to D5).
2. **Made-up videos:** the small family and the very large library (R2).
3. **Purposes, the database and settings,** with the Schema and the Rules (D6, D7).
4. **The index and a bare page:** artists, days, a list, and playing, from the folder (D28).
5. **The speed trial,** and what each browser plays (R3, D14).

**Stage 2. Taking videos in**

6. **What a file is:** what is inside, its fingerprint, and what is written in it (D4, D11, D14, D15, D22).
7. **Reading a name:** both purposes, dates, notes, tags (D16 to D21).
8. **Import:** copy, move, where it lies; filing; duplicates; what lies beside; stopping and going on; undo; the log (R4).

**Stage 3. Keeping them**

9. **Stills, strips and loudness** (D26, D27, R6).
10. **Scan and rebuild** (R7).

*Here the maintainer can bring in real videos with a command, and watch them.*

**Stage 4. Entertainment**

11. **Browsing and search:** the left panel, the query and its suggestions, the address, the dashboard (R8, R10).
12. **The artist's page and the whole player:** queue, keys, full screen, the small window, what cannot be played (R11, D14).
13. **Playlists, stars and plays** (R12).
14. **Texts and pictures of artists** (R8, D18).

**Stage 5. Home videos**

15. **Years, days and the first page** (R9).
16. **People and subjects:** their pages, *person or subject*, `tags.yaml`, the people file (D23 to D25, D34).
17. **Several vaults in one page** (R14).

**Stage 6. On its own feet**

18. **The service** (R13).
19. **The command and the questions,** and what Caixa will use (R15, D31).
20. **Every mode, end to end** (R16).
21. **qvideo's documentation and the testing guide** (R24).

*Here the maintainer tries it with real videos, from its own repository. What that brings up is settled before Caixa builds on it.*

**Stage 7. In Caixa**

22. **qvideo comes with Caixa:** `Video/`, doctor, the box's README, reset (R20, R23, D30).
23. **Bringing a vault or a folder in,** and its undo (R17, D32).
24. **The player in Caixa's window** (D38).
25. **The left bar, the dashboard, the years, the find box and the way back** (D36, D37).
26. **Tags become identities:** the migration, matching, Names to match with *a subject*, the people file (D33, D34).
27. **A person's videos** on their page and in their calendar (D35).
28. **The vaults in Settings,** and looking up beside the other jobs (R20, D39).
29. **A box with only video** (R19).

**Stage 8. Out of the photo library**

30. **qfoto: the clip of a Live Photo belongs to its photo** (D41).
31. **qfoto: the setting for videos,** and giving them away (D42, D43).
32. **The move in Caixa,** and one import for photos and videos (D40, D43 to D45).
33. **Every mode in Caixa, end to end,** with very large vaults.
34. **Documentation, testing guide and completion report** (R24).

## Risks and assumptions

- **Names of files are as people wrote them.** D16 to D20 are a best guess until real ones are seen. Ten or twenty names from each collection would settle more than any thought.
- **Many new tags at once.** A collection with hundreds of tags brings a long list to answer the first time. It can be answered in any order, and stopped at any time.
- **What does not play.** Without converting, a home video of an iPhone may not play in Firefox or Chrome on some computers, and one from a camcorder in no browser. An heir needs another player for
  these, which the note in the folder says.
- **Videos leave the photo map** when they leave the photo library, as this version has no map of its own. Where they were taken is kept.
- **Clips of Live Photos** that were converted, renamed or exported may have lost the mark that ties them to their photo. The second rule of D41 is for these, and is tried on made-up ones only.
- **The photo library that exists** is large and real. The move is rehearsed on copies, says everything beforehand, and is the last stage, so that qvideo has been tried by then.
- **Copying videos** needs as much room again. Moving on the same disk needs none.
- **Room for stills:** about 100 KB for each video, so some 5 GB for 50,000. Measured in ticket 9.
- **Safari and Firefox** cannot be tested in the container.
- **The name `qvideo`** is taken on PyPI by a framework for scientific cameras. qvideo is installed from its own repository, as qfoto and qaudio are, so nothing depends on it.

## Open questions

1. **Several people in one video:** in several brackets, `[Ana Cruz] [Rui Prado]`, or in one, `[Ana Cruz, Rui Prado]`? Several brackets are always several tags. Unless the maintainer says
   otherwise, a comma within one separates two tags as well, and `&` and `and` do not. Needed by ticket 7.
2. **The repository `tonyknight/qvideo`** and a token for it, kept in Caixa as the secret `QVIDEO_MIRROR_TOKEN`, are for the maintainer to make. The mirror waits for them; nothing else does before the end of
   stage 3.
