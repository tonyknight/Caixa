---
title: qvideo Rules
created: 2026-12-29
status: part of the Requirements approved on 2026-12-29
---

# qvideo Rules

How qvideo treats videos: where files go, how a video is known, how names, dates and tags are read, and how a vault is kept in step
with its files. Its companion, `(2026-12-29) qvideo Schema.md` ("the Schema"), describes the database and says where each value comes from.

## Contents

1. [Principles](#1-principles)
2. [Folders](#2-folders)
3. [Knowing a video by its film](#3-knowing-a-video-by-its-film)
4. [Names of entertainment](#4-names-of-entertainment)
5. [Names of home videos](#5-names-of-home-videos)
6. [Dates of home videos](#6-dates-of-home-videos)
7. [People and subjects](#7-people-and-subjects)
8. [Artists](#8-artists)
9. [Taking files in](#9-taking-files-in)
10. [What plays where](#10-what-plays-where)
11. [Stills and strips](#11-stills-and-strips)
12. [Keeping in step](#12-keeping-in-step)
13. [Playlists](#13-playlists)
14. [What you did with it](#14-what-you-did-with-it)
15. [Looking things up](#15-looking-things-up)
16. [Texts and pictures of artists](#16-texts-and-pictures-of-artists)
17. [The service](#17-the-service)

---

## 1. Principles

- **A file is never changed, and never gets another name.** qvideo writes nothing into a video and converts none. What is said about one is said
  by its name, by what its maker wrote inside, and by its owner, who gives it another name with any program.
- **Names of files come first.** What stands in a name was put there by a person. What a camera or a program wrote inside comes second.
- **Every video ends as one of four:** taken, there already, left with a reason, or failed with an error.
- **Again is safe.** The same files and settings give the same database. Anything may be stopped and run again.
- **Too little is better than wrong.** What cannot be told is left empty, and can be found with `missing:`.

## 2. Folders

`filing` in the vault's `purpose.yaml` is a list of places, the best first. A new file goes to the first one whose values are all known.
The last place needs only `{file}`, so every file has one.

| Value | What it is |
|---|---|
| `{artist}` | the first artist, as the name is shown |
| `{year}` | the year of its date |
| `{file}` | the file's own name, always the last part |

```text
The Paper Lanterns/[The Paper Lanterns] [Night Ferry] [1981].mp4
Unsorted/loose.avi

2004/(2004-07-04) 18-30-05 [Ana Cruz].mp4
2023/IMG_1234.MOV
Undated/clip.mp4
```

- **An artist has one folder.** When the vault has one already, new files go there, however they write the name.
- **When a folder has another video of the same name already,** ` 2` is put before the ending, then ` 3` and so on. This is the only way in which a
  file's name ever changes, and the summary says so. Names are compared as the disk compares them, and claimed in one step.
- **Signs that some disks refuse** are replaced in a folder's name only: `/`, `\` and `|` by `-`, `: ` by ` - ` and `:` by `-`, `"` by `'`; `?`, `*`, `<`, `>` are left out.
- **Several vaults** side by side in a folder are a library. `index.html` in that folder shows all of them in one player; what it needs is in a `.qvideo` folder of its own beside it. It is made
  when the second vault is there, and brought up to date whenever one of them is. Nothing about the vaults is kept there: each is whole in itself, and one that is taken elsewhere opens there by
  itself. A search looks in one vault or in all, but each has its own playlists and its own queue, so entertainment and home videos never mix. No such page is made in a home folder, nor where
  another program keeps its library. A vault cannot be inside another one.

## 3. Knowing a video by its film

A video's fingerprint is the SHA-256 of its film: the bytes of its picture and sound. A corrected date, a tag, another name of the file does not change it.

| Inside | What is counted |
|---|---|
| MP4, MOV, M4V | the media data: every `mdat` box, without its head, one after the other |
| Matroska, WebM, AVI, MPEG, WMV and anything else | the whole file |

- **The same film twice is taken once.** The second is left where it is, and the summary and the log name the one the vault has. When both are in one import, the
  one whose name says more is taken. When the name of the one that is left has a tag that the other lacks, the summary names both.
- When moving, the original of a duplicate is removed only when the vault holds the same file byte for byte, and just the same of what lies beside it, such as a sidecar.
- In a folder used where it lies nothing is left out: both are listed.

## 4. Names of entertainment

`[Artist] [Title] [Year]` is the form. This is how it, and what comes near it, is read:

- **Brackets:** when a name begins with `[`, the first bracket is the artist and the second the title, whatever is in it: `[Rui Prado] [1999] [2004]` is the video
  *1999*. Of those that follow, the first with four digits from 1890 to next year is the year, and every other is a note: `[Live]`. A whole date,
  `[1981-05-02]`, counts like a year. What stands outside before the second square bracket is the title: `[Artist] Title [1981]`.
- **A dash:** without brackets, `Artist - Title`, with a space on both sides of `-`, `–` or `—`. A year in brackets or parentheses at the end is the year, and any other
  bracket at the end a note.
- **Numbers in front** are left out when they are those of a track: before a bracket, with a zero (`03 `), with a point (`3. `), or before a dash and another (`3 - Artist - Title`).
  `50 Cents - Title` keeps its number. An artist who is only a number needs brackets: `[311] [Down]`.
- **In a name without a space,** `_` stands for one.
- What only says that nothing is known is no artist: `Unknown Artist`, `Various Artists`.
- **When the name has no artist,** what is written in the file counts; then the name of the nearest folder it came from, unless that is a year, a decade, or a word such as
  `Videos`, `Movies`, `Downloads`, `Music Videos`, `Unsorted`, `Rock`: then the one above it. The folder that was brought does not count itself.
- **When the name has no title,** what is written in the file counts, then the file's name as it is, but for a year in brackets at its end: `Low Tide (1978)`.
- **The year is never taken from the date of the file.**

| Name | Artist | Title | Year | Note |
|---|---|---|---|---|
| `[The Paper Lanterns] [Night Ferry] [1981].mp4` | The Paper Lanterns | Night Ferry | 1981 | |
| `[PAPER LANTERNS] [Salt feat. Rui Prado] [1983].mp4` | The Paper Lanterns; guest Rui Prado | Salt | 1983 | |
| `[Rui Prado] [1999] [2004] [Live].mp4` | Rui Prado | 1999 | 2004 | Live |
| `Marta Quill - Low Tide (1978).mp4` | Marta Quill | Low Tide | 1978 | |

## 5. Names of home videos

`(YYYY-MM-DD) HH-MM-SS [Tag Name]` is the form. Each part may be missing.

- **The date** stands at the beginning, with or without parentheses or brackets: `(2004-07-04)`, `2004-07-04`, `(2004-07)`, `(1994)`. A year alone is a date only in
  parentheses or brackets, and only from 1890 to next year. Of an impossible day the month is kept, and of an impossible month the year.
- **When none stands there,** the first one elsewhere counts, when it stands in brackets, or is a whole day: `Summer at the lake (1994)`.
- **What phones and programs write** is read as well: `VID_20230506_141000`, `WhatsApp Video 2023-05-06 at 14.10.00`.
- **The time** follows the date: `18-30-05`, `18.30.05`, `18-30`, also in the same bracket or in one of its own.
- **A tag** is what stands in square brackets or in parentheses, wherever it is. A comma divides two: `[Ana Cruz, Rui Prado]`. `&` and `and` do not.
- **A number, a time or a date is no tag:** `[042]`, `(2)`, `[2004-07-05]`, `[July 2004]`, `[2nd]`, `[18h30]`. Nor is what only says how sharp the picture is, `[1080p]`, `[4K]`, or
  what a camera calls a file. `[4th of July]` and `[2nd birthday]` are tags.
- **A bracket within a bracket** is a tag of its own.
- **The title** is what stands outside the brackets, behind the date. Names that cameras give (`IMG_1234`, `MVI_0001`, `DSC01234`, `VID_20230506_141000`, `GOPR0012`) are
  no title, and nothing without a letter in it is one.

| Name | Date | Time | Tags | Title |
|---|---|---|---|---|
| `(2004-07-04) 18-30-05 [Ana Cruz].mp4` | 2004-07-04 | 18:30:05 | Ana Cruz | |
| `(2004-07-04) [Rui Prado] [Lake House] The boat.avi` | 2004-07-04 | | Rui Prado, Lake House | The boat |
| `(2004-07-04) 18-30-05 [042] (Ana Cruz).mov` | 2004-07-04 | 18:30:05 | Ana Cruz | |
| `(1994) Summer at the lake.mpg` | 1994 | | | Summer at the lake |
| `IMG_1234.MOV` | | | | |

## 6. Dates of home videos

In this order:

1. **The name of the file.** When what is written inside says the same day, or the same as far as the name goes, the rest comes from there: a name with `(2004-07-04)` and a
   camera that wrote `2004-07-04 18:30:05` give both.
2. **What a camera or phone wrote into the file,** in the order of the Schema, section 5. The time is that of the clock where it was taken. When only UTC is known, it is moved into the
   time zone of the vault's settings. Dates before 1970 and in the future are what a camera writes whose clock was never set, and do not count.
3. **The folder it came from,** the nearest that says one year: `1994`, `1994-08`, `Summer 1994`; not `1994-1996`.

- **When the folder says an earlier year than the file does, the folder is right:** a tape has the day on which it was copied written into it. This holds only for what is written inside, never for
  a date in the file's name.
- **The date on which a file was last changed never counts,** nor does the one on which it was made.

## 7. People and subjects

- **The same tag** is one that is the same without capitals, accents, signs and spaces.
- **A tag in a field that is for people is a person,** and one among the keywords a subject. One of a nested tag is a person when a level above it means people: `People`, `Persons`, `Family`,
  `Friends`, `Who`, and the like. The same tag as a person and as a keyword is a person.
- **A tag in a file's name can be either.** It is one already when `tags.yaml`, `people.json` or a field in any file of the vault says so. Else it is asked about, once.
- **`tags.yaml`** holds the answers, and is followed at the next import or scan, also when it was written by hand:

  ```yaml
  # Who is a person, and the other ways each is written.
  people:
    Ana Cruz: [Ana C, Aninhas]
    Rui Prado: []
  # What is something else: an event, a place, a thing.
  subjects:
    Lake House: [The lake house]
  # What is no tag at all, such as a remark in brackets.
  none: [copy, final]
  ```

- **Asking.** `qvideo tags <vault>` goes through the tags that wait for an answer, those of the most videos first, and writes `tags.yaml`. With the service they are answered on the page as well: *Person*, *Other*, the same
  as another, or no tag. After an import or a scan qvideo says how many wait;
  the page lists them under *What needs an answer*, with the videos that have no date. Until it is answered, a tag is shown and found as a tag.
- **No file's name is ever changed for an answer,** and no file is read again: every spelling is kept with its video, so what was made one can be two again.
- **`people.json`** is written by another program that knows people, such as Caixa:

  ```json
  {
    "people_version": 1,
    "back": {"name": "My box", "link": "../../index.html"},
    "people": [
      {"name": "Ana Cruz Prado", "names": ["Ana Cruz", "Aninhas"], "link": "../../people/ana.html"}
    ]
  }
  ```

  `name` is needed; `names`, their other names, and `link`, a page about them, are not. A name belongs to one person only. `back` is the way back from the page to what the vault is part of.
  A link is a web address, or a path from the folder of the vault.
- **When both speak:** `tags.yaml` decides what something is, so a name that the owner calls a subject or no tag stays that. `people.json` decides how a person is called and which page is theirs. Their
  other names are those of both.

## 8. Artists

- **The same name** is one that is the same without capitals, accents, signs and spaces, without `The` in front or `, The` behind, and with `&` and a `+` between words
  read as `and`.
- **The name shown** is the owner's choice in `names.yaml`; else the way it is written most; of several, the one with more capitals and accents, but not all in capitals.
- **Guests** follow `feat.`, `ft.`, `featuring` or `with` in brackets, in the artist or the title, and `feat.`, `ft.` or `featuring` without. Several guests are divided at `,` and `&`
  only here, where they are a list. The words are left out of the title that is shown.
- **A name with `&`, `,`, `/` or `and` in it is never cut,** unless `names.yaml` says who they are.
- **What is only probably one** is listed for the owner and changes nothing: `Prado, Rui` and `Rui Prado`, and names of eight letters or more that differ in one, or of sixteen in two.
  Names that differ in a number are not. `qvideo lookup --check` asks about each pair, once; it asks no source for that, so it does so where looking up is turned off as well.
- **An artist is no person of home videos,** and nobody in home videos is an artist, whatever they are called.

## 9. Taking files in

- Folders are read all the way down. Names that begin with a dot, and the libraries of other programs, are passed by. What is no video is not mentioned.
- **What is inside decides, not the ending.** A sound or a picture alone is no video. Copy-protected videos are left, and named.
- **The clip of a Live Photo is part of its photo** and is left, when the photo lies beside it: both have the same mark from the phone. Files of Apple's Photos, `IMG_2001.HEIC` with
  `IMG_2001.MOV`, are the usual case.
- **What lies beside a video comes along** when it has the same name but for its ending: a picture (`.jpg`, `.jpeg`, `.png`, `.webp`), `.xmp`, and subtitles (`.srt`, `.vtt`, `.ass`, `.sub`, `.idx`), also
  with a language in between (`.en.srt`).
- **Before anything is written** every file is looked at, and each gets its place. So qvideo can say what it is about to do, and how much room it takes.
- **Then, for each file:** copy it into `.qvideo/incoming/`, read the copy back and compare it, claim its name and put it there in one step, write its rows. When moving, the original goes last; on the same
  disk the file is moved itself. What an import that was stopped left in `incoming/` is removed by the next.
- **In a folder used where it lies** nothing is copied, moved or given another name.
- **What came in before is not opened again** when copying: a file in the same place in the same folder, with the same name, size and time.
- **An import can be taken back:** the files it brought go into a folder that is named for it, as they are, and what was there before stays. Nothing is deleted.
- Every import and scan has a log in `.qvideo/logs/`, a table with a line for each file.

## 10. What plays where

| `plays` | Inside |
|---|---|
| `yes`: in every current browser | H.264 with 8 bits a colour and 4:2:0, in MP4, M4V or MOV, with AAC, MP3 or no sound; VP8, VP9 or AV1 in WebM, with Vorbis, Opus or no sound; AV1 or VP9 in MP4 with those sounds |
| `some`: in those that can | H.265 in MP4 or MOV; H.264 with more than 8 bits a colour or other than 4:2:0; H.264, H.265, VP8, VP9 or AV1 in Matroska; any of the above with a sound that only some play (AC-3, E-AC-3, uncompressed) |
| `no`: in none, or not to be relied on | everything else: AVI, MPEG-1 and MPEG-2, DV, WMV, Flash, ProRes, Motion JPEG |

The page tries every one of them, whatever this says, and only then says that it cannot. What this says is used to tell beforehand, and for `browser:no`.

A browser that does not know the picture of a file may still play its sound alone, and says nothing of it. The page notices, and treats such a
video as one it cannot play. One that plays the picture and leaves the sound out says nothing either; the page notices that too, and says so.
With the service there is a button beside each that opens the file in this computer's own player.

Found by trying in Chromium 159, with a film of each kind (`python tests/kinds_page.py <folder>` makes them, and a page that tries them all
in whatever browser it is opened with).

## 11. Stills and strips

- **The still** is the picture beside the video, when there is one. Else it is one from the video: a tenth of the way in, but no later than a minute; and when that one is black, white or of one colour,
  the first in the strip that is not. When all are, it stays.
- **The strip** is ten small pictures side by side, spread over the whole length, from five hundredths to ninety-five. A video shorter than two seconds has none.
- They are in `.qvideo/stills/`, named by the first 16 digits of the film's fingerprint: `-s.jpg` with 480 pixels on its longer side, `-l.jpg` with 1,280, for the player, and `-strip.jpg`, each picture 160 wide or high. They
  can be made again from the videos at any time.
- They are made after the videos came in, when one can already watch, and go on where they stopped.
- What cannot be decoded gets a plain tile with its name.

## 12. Keeping in step

- A scan compares each file's size and time with what the database has, and reads again what differs, is new, or was read by an older reader. The same for what lies beside it.
- **A file that is new and has the film of one that is missing is that one:** moved or renamed. It keeps its stars, plays and place in playlists. Its name is read again.
- **The folder in which its owner put a file counts** before those it came from: `Rui Prado/loose.avi` is one of Rui Prado, and `1987/clip.mp4` is from 1987. The folder in which qvideo filed it says nothing new.
- What was looked into and left, such as the clip of a Live Photo, is not opened again until it is changed.
- What is not found is marked as missing. It is not forgotten: when it is there again, everything is as before. When a whole folder at the top cannot be read, or nothing at all is found, the scan stops and marks
  nothing: a disk is probably not there.
- **It moves one kind of file:** what is in `Unsorted` or `Undated`, is new or was changed, and now has a better place; unless `file_unsorted` is false, or the folder is used where it lies.
- Then come the texts, the playlists, the names and tags, the stills and the page. A scan that finds nothing new writes nothing.
- **`qvideo rebuild` makes the database again** when it is lost or broken: from the files themselves, from `imports.jsonl`, and from the answers. It moves and changes no file, and the database there was stays until
  the new one is complete.

- **A vault can be copied or moved whole,** as any folder: it holds everything about itself, and only paths from its own folder. It goes on where it lies then, and
  nothing is read or made again.

## 13. Playlists

- **A playlist is a JSPF file in `Playlists/`**, ending in `.json` or `.jspf`: `{"playlist": {"title": "…", "track": [{"title": "…", "creator": "…"}]}}`. More than titles and artists is not needed; `duration` in
  thousandths of a second, `annotation`, and what else JSPF has may be there.
- **A home video is called by the name of its file** there, with or without its ending: `{"title": "(2004-07-04) 18-30-05 [Ana Cruz]"}`. Its title will do as well, if there is one and nothing else is called so.
- **An entry is found** by the fingerprint in its `identifier` (`qvideo:` and the fingerprint, or its first 16 digits or more); else by its `location`, seen from the playlist or from the vault; else by title and
  artist, without regard to capitals, accents and signs. A guest counts as an artist, and so does one of several. An entry without an artist is found only when there is no doubt.
- **What stands behind a title** and says nothing of the film, such as *(Official Video)*, *[HD]*, *(feat. …)* or *(Remastered)*, is not needed. Anything else, such as *(Live)* or *(Acoustic)*, is another
  video: it is found only if there is one with that remark. Of several, the one of the year that is said comes first, then the one without a remark, then the one of the same length, then the earliest.
- **What is found without a fingerprint gets it written into the file**, and nothing else is changed in it but its line breaks: a line for each video. So a renamed or a moved file loses no entry.
- What is not found stays in the file, is named on the page, and is looked for again at every import and scan.
- **A query is a playlist** that keeps itself up to date: `"extension": {"https://github.com/tonyknight/qvideo": [{"query": "genre:soul year:1970..1979", "sort": "-year"}]}`. Written by hand, a `"query"` beside the
  title does too.
- **Videos that are dragged onto a playlist** are put at its end; those that are on it already are not put there once more. One that keeps itself up to date takes none.
- **On the page:** opened from a folder, it keeps a playlist that is made or changed there in the browser, and *Save as a file* gives the file for `Playlists/`.
- **With the service** each change goes into the file itself, under the playlist's name. If the file was changed meanwhile by somebody else, that change stands, and the page says so and shows it.

## 14. What you did with it

- All of it is kept by the fingerprint of the film, in `listening.json` and `plays/`: a renamed or a moved file, or a rebuilt database, loses nothing.
- **A video counts as watched** when it ran to its half, or for four minutes. Opened from a folder, the page can write nothing down: the browser remembers the last 500 for the first page. The
  service writes each into `plays/`.
- **Stars** are given with the service: beneath the video, in the menu, and with the keys 0 to 5 for what plays. 0 takes them away.
- **A long video goes on** at the second where it was left. The browser remembers it for the last 300; the service writes it into `listening.json`.
- **Nothing is lost while the service is away,** or an import is writing into the vault: the browser remembers what was done, and sends it until the vault has it. What is sent twice counts once.

## 15. Looking things up

- **Only for entertainment, and only about its artists.** Nothing is ever asked for a vault of home videos, whatever its settings say.
- **Who is asked:** MusicBrainz for facts and pages elsewhere; Wikidata for which article and which picture belong to someone; Wikipedia for the text; Wikimedia Commons for the picture, who made it, and its licence.
  qvideo says that it is qvideo and where its code is. It sends names of artists, up to three titles of each, and the numbers these sources gave, and nothing about its user.
- **About whom:** every artist here, and a guest who is on ten videos or more. Not those under `leave` in `names.yaml`.
- **An artist is found by their songs.** MusicBrainz is asked in one question who recorded songs with these titles: up to three, those with about sixteen letters first, and without guests and remarks such as `(Live)`.
  They have to have the artist's name as well, capitals, accents and signs aside, also when it is one of their other names there. Of several with one name it is the one with all the songs that any other has, and more.
  When that does not tell, it is nobody: no text and no picture rather than those of someone else. When another video of theirs comes, they are asked about again.
- **Several who are credited together**, such as `Ana Reis & Rui Prado`, get no picture or text of one of them.
- **Who has a namesake there is for the owner to choose:** `qvideo lookup --check`. The answer is kept in `names.yaml`, as the page about them under `links`, or as a name under `leave`. Such a page can be written there by
  hand as well: `https://musicbrainz.org/artist/...` or `https://www.wikidata.org/wiki/Q...`.
- **A picture** is the one that Wikidata names for them; else the one of their Wikipedia article, when it is free; else a logo that Wikidata has. The first of these that Wikimedia Commons has a licence for is taken.
- **How often:** MusicBrainz once a second. While it takes long to answer, up to four questions wait for it, and still only one begins each second. Wikidata, Wikipedia and Wikimedia Commons are asked one question at a
  time, all three together, and no more than 170 a minute; pictures come two at a time. That is what these sources ask of programs. One that says how long to wait is waited for, up to two minutes. One that fails three
  times in a row, refuses, or cannot be reached is left alone, and is asked the next time.
- **What was answered** is in `.qvideo/found/`, one file each, and is not asked again. It is when another video of someone unknown has come, when another page was chosen, for a source that did not answer, for the texts
  when the language of the settings is another, and for all with `qvideo lookup --again`.
- **Who has no photo or no text, and why,** is what `qvideo lookup --missing` lists. Everyone is there once, with one reason.
- **Turned off** with `look_up: off` in `vault.yaml`: then nobody is asked anything.

## 16. Texts and pictures of artists

- **`about.md`** is one file for each artist that something was found of, in their folder. Between two lines of `---` stand its fields, as `name: value`; then a title, the text, and `## Notes`, which are yours: a look-up
  never writes there. It can be changed with any editor, and the page shows it after the next scan. In a folder that is used where it lies, and for one without a folder, it is in `.qvideo/about/`, named after them.
- **What you changed stays.** qvideo knows what it wrote. A field or a text that is still the same follows a new answer; one that is different is yours for good; one that you took out stays out, and so does a whole file
  that you removed, until `qvideo lookup --again`. In a file that was there before qvideo wrote anything, only what is missing is added.
- **A file of your own** needs no look-up: write an `about.md` in the folder of an artist, or anywhere with the field `artist`. Of two about the same artist, the one in their folder is read. One that cannot be read is named
  and left as it is.
- **The picture** is `artist.jpg` beside it, or `.png` or `.webp`. One that you put there is never replaced, and has no credit line of another. With the service it can be dropped onto the
  artist, or chosen; a picture that is there is asked about first.
- **Without a picture** the page shows a still of a video of theirs. Without that, the first letters of the name.
- **Templates** say what is in the file and where the page shows it. qvideo's own can be replaced by a vault's: `.qvideo/templates/artist.md` and `artist.html`. In the Markdown one `{born}` stands for a value: a field or a
  paragraph whose value is not known is left out, and so is a heading with nothing under it. A field without a place in the HTML one is shown among the further facts.

## 17. The service

- **`qvideo serve <folder>`** serves a vault, or a folder with several of them, at `http://127.0.0.1:8369/`, or at the next free port. It answers this computer only, never the network. There is no password:
  whoever is signed in to this computer can open the page while it runs.
- **It keeps, in the vault's own files,** what is done on the page: playlists (13), stars, what was watched and where a long video was left (14), who or what a tag is (7), and pictures of artists (16). An import or
  a scan that runs meanwhile goes first; what waits is kept afterwards.
- **It opens a video in the computer's own player** when asked to on the page: a video of this vault and nothing else, chosen by its fingerprint and never by a path.
- **It gives** the page, its data, the pictures and the videos, and none of the vault's other files. Any place in a file is given at once, however large the file is.
- **`--read-only`** writes nothing at all: no change, no log. Videos can still be opened in the computer's player.
- **`qvideo serve --stop`** ends every one that runs, from any window; with a folder, only that one.
