---
title: qaudio Rules
created: 2026-12-25
status: part of the Requirements approved on 2026-12-25
---

# qaudio Rules

How qaudio treats audio: where files go and what they are called, how a recording is known, how dates and names are read, and how a
vault is kept in step with its files. Its companion, `(2026-12-25) qaudio Schema.md` ("the Schema"), describes the database and says
which tag each value comes from.

## Contents

1. [Principles](#1-principles)
2. [Folders and names of files](#2-folders-and-names-of-files)
3. [Knowing a recording by its sound](#3-knowing-a-recording-by-its-sound)
4. [Duplicates](#4-duplicates)
5. [Dates](#5-dates)
6. [Names of people, bands and shows](#6-names-of-people-bands-and-shows)
7. [What makes an album](#7-what-makes-an-album)
8. [Taking files in](#8-taking-files-in)
9. [Keeping in step](#9-keeping-in-step)
10. [Covers and pictures](#10-covers-and-pictures)
11. [Loudness](#11-loudness)
12. [Playlists](#12-playlists)
13. [What you did with it](#13-what-you-did-with-it)

---

## 1. Principles

- **Files that are there are not touched.** qaudio never writes a tag, and moves a file that is in the vault only when it could not be
  filed before and now can.
- **Tags are the truth; folders are for people.** A vault filed by any other plan is read just as well. A folder or a file's name is
  asked only for what no tag says, and the Schema's `cx_value_source` says so.
- **Every audio file ends as one of three:** taken, left with a reason, or failed with an error.
- **Again is safe.** The same files and settings give the same names and the same database. Anything may be stopped and run again.
- **What stands in a vault plays in every browser.**

## 2. Folders and names of files

`filing` in the vault's `purpose.yaml` is a list of places, the best first. A new file goes to the first one whose values are all
known. What stands in `[ ]` is left out when a value in it is not known. The last place needs only `{file}`, so every file has one.

| Value | What it is |
|---|---|
| `{various}` | `Various Artists`; known only when the album is of many artists (section 7) |
| `{artist}` | in a place with `{various}`: the song's artists with their guests. Elsewhere: whose the album is, or without an album the first of the song's artists |
| `{album}` | the album, without `(Disc 1)` and the like |
| `{show}` | the show |
| `{year}`, `{date}` | of the album, or the episode's own, as far as it is known: `1942-06-17`, `1942-06`, `1942` |
| `{disc}` | known only when the album has several discs |
| `{track}` | in two digits, or as many as the album's largest number has |
| `{title}` | the title; without one, the file's own name, without the number and the date it begins with |
| `{file}` | the file's own name |

So with the purposes that come with qaudio:

```text
The Paper Lanterns/1976 Night Ferry/01 Night Ferry.mp3
The Paper Lanterns/1981 Two Harbours/1-01 Salt.m4a        several discs
The Paper Lanterns/Lighthouse.mp3                         no album
Various Artists/1981 Harbour Songs/01 Rui Prado - Salt.m4a
Unsorted/Summer tape/03 Track.mp3                         an album, and nobody it is by
Unsorted/recording 14.mp3

The Harbour Watch/1942/1942-06-17 The Last Boat.mp3
The Harbour Watch/Undated/The Fog.mp3
```

- **An artist, an album and a show have one folder.** When the vault has one for them already, new files go there, however the tags write
  the name and whatever year they say.
- **Signs that some disks refuse** are replaced: `/`, `\` and `|` by `-`, `: ` by ` - ` and `:` by `-`, `"` by `'`; `?`, `*`, `<`, `>` and control characters are
  left out. A name does not begin with a dot, nor end with a dot or a space. The few names Windows keeps for itself (`CON`, `NUL` ...) get a `_`.
- A folder's or file's name has at most 120 characters, and 240 bytes; what is longer is cut at a word where it can be.
- The ending says what is inside: `.mp3`, `.m4a`, `.flac`, in small letters. (An `.mp4` or `.m4b` keeps its own.)
- **When a name is taken,** ` 2` is added before the ending, then ` 3` and so on. Names are compared as the disk compares them. A name is claimed in
  one step, so that two workers never write over each other.

**Several vaults.** Vaults side by side in a folder are a library. `index.html` in that folder shows all of them in one player; what it needs is
in a `.qaudio` folder of its own beside it. It is made when the second vault is there, and brought up to date whenever one of them is. Nothing about the vaults is kept there: each
is whole in itself, and one that is taken elsewhere opens there by itself. No such page is made in a home folder, nor where another program keeps its library.
A vault cannot be inside another one.

## 3. Knowing a recording by its sound

A recording's fingerprint is the SHA-256 of the bytes that hold its sound, and of nothing around them. A corrected tag, a new cover or another
name of the file does not change it. These are the bytes:

| Inside | What is counted |
|---|---|
| MP3, AAC without a container, Monkey's Audio, Musepack, WavPack | everything after the ID3v2 tags in front and the zeros behind them, up to the tags at the end: ID3v1 (`TAG`, 128 bytes, and `TAG+`, 227), Lyrics3, APEv2 |
| MP4 (AAC, Apple Lossless) | the chunks of the first audio track, in the order of the track's table (`stco` or `co64`, `stsc`, `stsz`); of a file in pieces, made for sending, all its `mdat` atoms |
| FLAC | everything after the last metadata block, up to an ID3v1 tag at the end |
| Ogg (Vorbis, Opus, FLAC, Speex) | the packets of the first stream after its header packets, one after the other |
| WAV, AIFF | the `data` or `SSND` chunk, without its head |
| WMA | the data object, without its head of 50 bytes |
| anything else | the whole file |

A file that was converted keeps the fingerprint of the sound it came from beside its own, so that the same file is known when it comes again.

## 4. Duplicates

- **The same sound twice is taken once.** The second is left where it is, and the log names the one the vault has. When both are in one import, the one
  whose tags say more is taken: first the one with an album, then the one with more tags, then the one whose path comes first.
- When moving, the original of a duplicate is removed only when the vault holds the same file byte for byte.
- In a folder used where it lies nothing is left out: both are listed, and shown as the same.
- **The same song in two qualities** is two recordings: the same names in artist and title, the same album, and lengths that differ by two seconds
  at most. Both are taken, and the page shows them as probably the same.

## 5. Dates

- A date is kept as far as it is known: a year, a month, a day. Zeros and impossible days are left out; `1976-00-00` is `1976`. A time of day is not kept.
- **The date a song is shown and filed by** is when it first came out; without that, when this release did; without that, when it was recorded.
- **An album's year** is the one its songs agree on; else the one most of them have; of several, the latest. It is taken from when they first came out
  if every song says that, else from the release.
- **An episode's date** is when it was broadcast, else the date in its tags, else one in the title, else one in the file's name. A date in the title or the
  name that fits the tag's and says more is used: a tag that says `1942` and a file called `1942-06-17 The Last Boat`.
- **In a title or a file's name** these are read as dates, when they stand by themselves: `1942-06-17` with `-`, `.`, `_` or a space between, `19420617`, `42-06-17`, `420617`, and
  the American `06-17-1942` and `06-17-42`. **Two digits for the year mean 1920 to 2019.** Of two readings, the older is right: `12-06-30` is 1930-12-06, not 2012. The date, and what
  joined it to the rest, is left out of the title that is shown and filed: `42-06-17 The Last Boat` is *The Last Boat*. `42-06-xx`, `42xxxx` and `42-00-00` say only a part of it.
- **An episode's number** is the one in its tags, else the one in front of its title or, with `ep`, behind it: `(012)`, `[ep 12]`, `ep012`, `#12`, `012` or `123`. It is left out of the title too. What has
  a number and no title is called *Episode 12*. A number that stood only in the name a file came with is kept, though the file is named by its date.
- **An episode's show** is its artist, without guests; else the album's artist, else the show in its tags, else the album, else what stands in front of the date in the file's name, when it is no
  abbreviation; else the folder it lies in. What is only called *Old Time Radio*, *OTR*, *Various Artists* or the like is no show. `Harbour Watch 1942` as an album is the show *Harbour Watch*, and 1942
  the date of what has none.
- **A folder says whose an episode is** only when nothing else does: the nearest one that can be the name of a show, up to the folder that is brought. `1942`, `1942-43`, `Season 2` and `CD 1` are parts
  of a show, so the folder above them counts. `Downloads`, `Music`, `Unsorted` and the like say nothing.
- **Episodes stand in the order** of their show, their date, and their title. Those without a date come last.

## 6. Names of people, bands and shows

- **The same name** is one that is the same without capitals, accents, signs and spaces, without `The` in front or `, The` behind, and with `&` and a `+` between words read
  as `and`. A name of signs alone is compared as it is. The same MusicBrainz number is the same name, however it is written.
- **The name shown** is the owner's choice in `names.yaml`; else the way it is written most; of several, the one with more capitals and accents, but not all in capitals, then the first in the alphabet.
- **Its place in lists** is what the tags say, when they do; else the name with `The`, `A` or `An` behind: `Paper Lanterns, The`.
- **Guests** follow `feat.`, `ft.`, `featuring` or `with` in brackets, in the artist or the title, and `feat.`, `ft.` or `featuring` without. In a title, `with` has a guest
  behind it only when it is written small and a name follows: *Salt (with Ana Reis)*, and not *Salt (With Strings)*. Several guests are divided at `,` and `&` only
  here, where they are a list. The words are left out of the title that is shown.
- **A name with `&`, `,`, `/` or `and` in it is never cut**, unless the tag itself keeps several, or `names.yaml` says who they are.
- **What only says that nothing is known** is no name: `Unknown Artist`, `Unknown Album`, `[unknown]`.
- **What is only probably one** is listed for the owner and changes nothing: names of eight letters or more that differ in one letter, or in two from sixteen on; and `Prado, Rui` and `Rui Prado`. Not
  when the letter is a digit, nor when both have a number at MusicBrainz. `qaudio names` goes through the list.
- **An answer is followed at the next import or scan,** also when `names.yaml` was written by hand. The songs concerned, and all that are on an album with them, are read again. No file moves for it.
- **`names.yaml`:**

  ```yaml
  # Each name as it should be shown, and the other ways it is written.
  same:
    The Paper Lanterns: [Paper Lantern, The Lanterns]
  # These are not one, whatever they look like.
  different:
    - [Ana Reis, Ana Reys]
  # A name that stands for several.
  several:
    Rui Prado & Ana Reis: [Rui Prado, Ana Reis]
  # A page elsewhere about someone, or several.
  links:
    Rui Prado: ../../People/Rui Prado.html
    Ana Reis:
    - https://musicbrainz.org/artist/00000000-0000-4000-8000-000000000001
    - https://ana.example/
  # Nothing is looked up about these.
  leave:
  - The Harbour Choir
  # The way back to what this vault is part of: its name, and a link.
  back:
    name: Caixa
    link: ../index.html
  ```

- **A link** is a web address, or a path from the vault's folder, written as in a web page (`%23` for a `#`). Anything else is refused, and the work does not begin. A page at MusicBrainz or Wikidata says who is
  meant (section 14); every other stands beneath their name. The way back is above the vault's name. What leads out of the folder that `qaudio serve` serves is left out there.

## 7. What makes an album

- Songs with the same album's name and the same owner are one album. Names of albums are compared as names of people are. `(Disc 1)`, `[CD 2]`, `, Disc 2` and the like at the end are
  left out, and are the number of the disc when no tag says it.
- Two albums never share a folder: the second gets ` 2` behind its name.
- **Whose it is:** what the tag for the album's artist says. Without one: for songs of the same album in one folder (folders for its discs count as one), the artist of at least half
  of them and of more than any other, guests left out; when there is no such artist, or the songs are marked as a compilation, it is **of many artists**. `Various Artists`, `Various` and `VA` mean the same.
- Songs that say different MusicBrainz numbers for their release are different albums when they have the same places on it.
- **Its cover** is the one most of its songs have.

## 8. Taking files in

- Folders are read all the way down. Names that begin with a dot, and the libraries of other programs (`.musiclibrary`, `.photoslibrary`), are passed by. What is no audio is not mentioned;
  the log says how many there were.
- **What is inside decides, not the ending.** Copy-protected songs are left, and named. A film is no audio.
- **Before anything is written** the tags of every file are read, and each gets its place. So an album is judged as a whole, and qaudio can say what it is about to do.
- **Then, for each file:** copy it into `.qaudio/incoming/`, or convert it there; read the copy back and compare it; claim its name and put it there in one step; write its rows. When
  moving, the original goes last. What an import that was stopped left in `incoming/` is removed by the next.
- **Converting** needs FFmpeg. Apple Lossless, WAV, AIFF and FLAC in another container become FLAC, compared sample by sample with what they came from; FLAC holds 24 bits at most, so
  that sound of 32 bits is rounded to 24. AAC without a container is put into one, as it is. Everything else becomes AAC, 128 kbit/s for each channel, at 48 kHz at most.
- **The tags of a converted file** are written by qaudio: every tag it reads, under the name the new container has for it, and the cover. Reading the new file gives the same values. The original of a
  converted file is never removed.
- **In a folder used where it lies** nothing is copied but what browsers cannot play, whose copy goes to `.qaudio/playable/`, named by the fingerprint of its sound. Plain WAV of 8, 16 or 24 bits
  plays in every browser, and gets none. What a person puts into another vault by hand is treated in the same way.
- Every import and scan has a log in `.qaudio/logs/`, a table with a line for each file.

## 9. Keeping in step

- A scan compares each file's size and time with what the database has, and reads again what differs, is new, or was read by an older reader.
- A file that is new and has the sound of one that is missing is that one: moved, renamed or tagged elsewhere.
- What is not found is marked as missing. It is not forgotten: when it is there again, everything is as before. When a whole folder at the top cannot be read, or nothing at all is found,
  the scan stops and marks nothing: a disk is probably not there.
- **It moves two kinds of files.** The first is what is in `Unsorted` or `Undated`, is new or was changed, and now has a better place, unless `file_unsorted` is false, or the folder is used where it lies. So what a
  person puts into `Unsorted` by hand is filed too, when its tags say enough.
- **The second is an episode in the folder of what was its show:** its tags were corrected, or qaudio reads them otherwise than before. It goes to the folder of its show (section 8), when the
  folder at the top that it lies in has the name of the show it had, or of another that its tags name (album artist, show or album). A folder with any other name is a person's own, and
  so is the place of a file that was put there since the last scan. The same setting turns it off, and a folder that is used where it lies is left alone. Songs are never moved so.
- **What is left in that folder:** the show's picture goes with the episodes, when all went to one show that has none. The text and the picture that qaudio itself put there go. Whatever else a
  person put there stays. Folders with nothing in them are removed.
- **An album's folder** is the one its first songs were filed in. When they lie elsewhere now, it is the one that all of them share, if nothing else is in it.
- Then come the texts, the playlists, the names, the covers and the page. A scan that finds nothing new writes nothing.
- **`qaudio rebuild` makes the database again** when it is lost or broken: from the files themselves, from `imports.jsonl`, which says when each came in and what it was converted from, and from `names.yaml`. It
  moves and changes no file, and the database there was stays until the new one is complete. How loud everything is is taken from it when it can still be read, and else heard again. Recordings that
  are missing at that moment are not in the new database; when their files are there again, a scan takes them in with the day they first came.

## 10. Covers and pictures

- **A recording's cover** is the front cover in the file, else the first picture in it; else a picture in its folder called `cover`, `folder` or `front`, or `AlbumArt` and the like, `.jpg`, `.jpeg`,
  `.png` or `.webp`; of several, the largest file. For a disc's folder, one in the album's folder does too. A picture beside the songs of several albums is the cover of none.
- **An album's cover** is the one most of its songs have.
- **An import brings the picture along** that lies beside the songs of one album, when one of them has none of its own: as `cover.jpg` or `.png` in the album's folder, unless that has one. The original stays.
- **When files are taken in,** the picture beside the songs of one album comes with them as `cover.jpg`. `artist.jpg` and `show.jpg` come along when everything beneath them is theirs, and so does any
  picture beside the episodes of one show, as `show.jpg`. An episode without a cover shows its show's picture.
- **A show has the picture that is in its files:** the one most of its episodes have; of several, that of the first by date and title. A `show.jpg` in its folder comes before it, and none is looked up.
- **A picture of an artist, album or show** that was looked up is `artist.jpg`, `cover.jpg` or `show.jpg` in their folder. One that is there already is never replaced.
- Each different picture is kept once in `.qaudio/covers/`, named by the first 16 digits of its SHA-256, as JPEG in two sizes: `-s` with 320 pixels on its longer side, and `-l` with 1,000. A smaller picture
  is not made larger. They can be made again from the files at any time, and one that nothing needs any more goes.

## 11. Loudness

- The loudness of a recording is its integrated loudness after EBU R 128 (ITU-R BS.1770), kept with its loudest sample. An album's is that of its songs one after the other, worked out from the same
  blocks of 400 milliseconds. An album is measured again when it gains or loses a song.
- A song counts as played in its album when the one before or after it in the queue is of the same album, and the queue is not shuffled.
- Played alone, or mixed with others, a song is turned up or down to the vault's `loudness`, -18 LUFS; never so far up that its loudest sample would come within a decibel of being cut. An album played in its order is turned up or down as a
  whole, so that its quiet songs stay quiet.
- From the folder a page can only turn down: songs quieter than the setting are played as they are. With the service they are turned up too, as far as the loudest sample allows; an album as far as the
  loudest of all its songs does.
- **Joins.** The next song is made ready while one plays, and is started a hair before the end. With the service, a song that follows another of the same album, in the album's order or not, begins at the very
  sample after the last: both are decoded, a second after the first began, and the decoded sound takes over from the player at the sample it is at. So nothing waits for it. It needs about 100 MB of
  memory for every five minutes; songs of fifteen minutes or more, episodes, and what is played at another speed are joined as from the folder. Sound is given out with 44,100 samples a second, as CDs have; songs
  of another rate are a sample or two off at a join.

## 12. Playlists

- **A playlist is a JSPF file in `Playlists/`**, ending in `.json` or `.jspf`: `{"playlist": {"title": "…", "track": [{"title": "…", "creator": "…"}]}}`. More than titles and artists is not needed;
  `album`, `duration` in thousandths of a second, `annotation`, and what else JSPF has may be there.
- **An entry is found** by the fingerprint in its `identifier` (`qaudio:` and the fingerprint, or its first 16 digits or more); else by its `location`, seen from the playlist or from the vault; else by
  title and artist (section 6), without regard to capitals, accents and signs. Then a remark at the end of a title, such as *(Remastered 2009)*, *(feat. …)* or *- Mono*, is not needed. Of several, the
  one of the same album, then of the same length, then not on a compilation, then the earliest. An entry without an artist is found only when there is no doubt.
- **What is found without a fingerprint gets it written into the file**, and nothing else is changed in it but its line breaks: a line for each song. So a corrected tag, a renamed or a moved file loses no entry.
- What is not found stays in the file, is named on the page, and is looked for again at every import and scan.
- **A query is a playlist** that keeps itself up to date: `"extension": {"https://github.com/tonyknight/qaudio": [{"query": "genre:soul year:1970-1979", "sort": "-year"}]}`. Written by hand, a `"query"` beside
  the title does too.
- **Lists of other programs** (`.m3u`, `.m3u8`) in an imported folder, or in one that is used where it lies, become playlists; the list itself stays as it is. A list that only names the album
  it lies beside becomes none. Each is taken once: a playlist that is removed does not come back.
- **Songs that are dragged onto a playlist** are put at its end, in the order they stand in the list; those that are on it already are not put there once more, and the page says how many. One that
  keeps itself up to date takes none.
- **On the page:** opened from a folder, it keeps a playlist that is made or changed there in the browser, and *Save as a file* gives the file for `Playlists/`. With the service (`qaudio serve`) it is
  written into its file at once; a new title is a new name for the file, if it was named after the old one, and *Delete* deletes the file. What else a file says stays. A file that somebody
  changed meanwhile is never written over: the page says so, and shows it as it is. A file that is put there is on the page when one comes back to it.

## 13. What you did with it

- **`qaudio history`** reads the library file that Apple Music and iTunes export (*File > Library > Export Library*): when each song was added, how often and when last it was played, its stars, and the
  playlists. Films and stations in it are passed by, and stars that the program worked out from an album's are not taken.
- **A song of it is found** by the place its file had, when its title or its length (within 5 seconds) agrees: the import's logs know where each file came from, and a path of another computer counts
  when its folder and file are the same. Else by title and artist (as an entry of a playlist is, section 12), when the album or the length agrees. What is not found is named in the log.
- **Nothing is counted twice.** The same file, or a newer one, can be read again: the earlier date added, the higher count, the later last time and the newer stars are kept. A song that is twice in one
  library is one here, with the plays of both. Stars given in qaudio stay.
- **When a song was added** is the earlier of the two: when that program had it, and when it came into the vault.
- **Its playlists** become files in `Playlists/`, with what is not here. A smart one comes with the songs it had when the library was exported. Each is taken once; one with the name of a playlist that
  is here already is left out, and so is one with nothing on it that is here, until something is.
- All of it is kept by the fingerprint of the sound, in `listening.json` and `plays/`: a corrected tag, a moved file or a rebuilt database loses nothing.
- **A song counts as played** when it was heard to its half, or for four minutes. Opened from a folder, the page can write nothing down: the browser remembers the last 100 for the first page. The service
  writes each into `plays/`.
- **Top artists, albums and genres** on the first page go by plays: those of all songs, but not for a guest. Where fewer than ten of them were ever played, artists and genres go by how many songs they have,
  and no albums are named. Shows and stations are treated as artists are.
- **Stars** are given with the service: in a list, in the menu, with the keys 0 to 5, and for what plays. None given is 0, which also hides those a file has.
- **An episode goes on** at the second where it was left, but for its first ten seconds. When all but its last minute, or its last 3 percent if that is less, was heard, it is marked as heard, and
  begins anew the next time. The mark can be set and taken away by hand. Heard again, an episode keeps its mark. Opened from a folder, the browser remembers all of this; the service writes it into
  `listening.json`, and whatever was said last counts.
- **Nothing is lost while the service is away,** or an import is writing into the vault: the browser remembers what was done, and sends it until the vault has it. What is sent twice counts once.
- **What to go on with** in a show is the episode that was left last; when another one was heard to its end after that, the first after it that was not heard. After the last of the queue comes the
  show's next episode by date.

## 14. Looking things up

- **Who is asked:** MusicBrainz for facts, albums and pages elsewhere; Wikidata for which article and which picture belong to someone, and for shows; Wikipedia for the text; Wikimedia Commons for the
  picture, who made it, and its licence; the Cover Art Archive for covers. qaudio says that it is qaudio and where its code is. It sends names of artists and shows, titles of albums, those of up to three
  songs of an artist, and the numbers these sources gave, and nothing about its user.
- **About whom:** every artist here, and their albums; anyone else credited on ten recordings or more; albums of many artists whose tags have their MusicBrainz number. In a vault for spoken word, the
  shows. Not those under `leave` in `names.yaml`.
- **An artist is found** by the MusicBrainz number in the tags. Without one, by the name, capitals, accents and signs aside (section 6), also when it is one of their other names there: and then only when
  an album here is theirs. Of several with one name, it is the one that has all the albums here that any other has, and more. Titles of albums are compared as names are, and without what only says
  which edition it is: `(Remastered)`, `[Deluxe Edition]`, ` - Single`. When three or more have the name, MusicBrainz is asked at once which of them released albums with these titles; only when that
  does not tell are the albums of each looked at.
- **Or by their songs.** For an artist without an album here, or when no album here tells who it is, MusicBrainz is asked in one question who recorded songs with these titles: up to three, those with about
  sixteen letters first, and without guests and endings such as `(Live)` or ` - Remastered 2009`. Of several with one name it is, again, the one with all the songs that any other has, and more. Several who
  are credited together, such as `Ana Reis & Rui Prado`, are found when those very names are credited with the song; they get the cover below, but no photo or text of one of them. An artist who is only on albums
  of others, and whom the songs do not tell, stays without; they are not on the list to choose from. When other songs of theirs come, they are asked about again.
- **A cover that stands for an artist** who has neither a photo nor an album with a cover here is looked up as well: that of an album of their own which one of these songs is on; or of any album of theirs, when
  they were found by an album or a number. It is never that of a compilation, a soundtrack, or a record of others. An album goes before an EP, that before a single, one from a studio before one from a stage, and
  the earliest of several; the first three are tried. It is in `.qaudio/found/pictures/`, and counts as no photo.
- **An album is found** by its number in the tags, else by its title among the artist's own. When they used a title several times, by its year; else it is the one that is a plain album; else none.
- **A show is found** when it has the same name at Wikidata, is a radio or podcast series there, and ran when the episodes here were heard, give or take a year; and when no other is all this too.
- **Everyone else with a candidate of the same name is for the owner to choose:** `qaudio lookup --check`. The answer is kept in `names.yaml`, as the page about them under `links`, or as a name under
  `leave`. With the service the page has the same list, *To check*, as long as someone is on it; the one who is chosen there is looked up at once. Such a page can be written there by hand as well: `https://musicbrainz.org/artist/...` or `https://www.wikidata.org/wiki/Q...`.
- **A picture** is the one that Wikidata names for them; else the one of their Wikipedia article, when it is free; else a logo that Wikidata has. The first of these that Wikimedia Commons has a licence for
  is taken. Whoever has none, and was last asked about by a qaudio that knew fewer ways, is asked about once more, without MusicBrainz when that knows nothing new.
- **How often:** MusicBrainz once a second. While it takes long to answer, up to four questions wait for it, and still only one begins each second. Wikidata, Wikipedia and Wikimedia Commons are asked one
  question at a time, all three together, and no more than 170 a minute; pictures come two at a time. That is what Wikimedia asks of programs. A source that says how long to wait is waited for, up to two
  minutes; one that only says that it was too much, for five seconds and longer. One that fails three times in a row (MusicBrainz: four questions, three times; pictures: six of them), refuses, or cannot be
  reached is left alone until qaudio is started again, and is asked the next time.
- **What was found is on the page** after the first artist, and then about once a minute while the rest is asked for.
- **What was answered** is in `.qaudio/found/`, one file each, and is not asked again. It is when an album has come that was not known then, when another page was chosen, for a source that did not answer,
  for the texts when the language of the settings is another, and for all with `qaudio lookup --again`.
- **Who has no photo or no text, and why,** is what `qaudio lookup --missing` lists, and with the service *What's missing* on the page. Everyone is there once, with one reason: only you can say who is meant; a
  source did not answer; nobody was asked about them yet, or looking up is turned off; they were found, and there is no free photo, or no article; the source does not know them; they are only on albums of
  others, and their songs do not tell who they are; they are several artists together; you took it away; you said that nobody is meant. A look-up ends with how many there are.
- **Turned off** with `look_up: off` in `vault.yaml`: then nobody is asked anything.

## 15. Texts and pictures

- **`about.md`** is one file for each artist, album and show that something was found of. Between two lines of `---` stand its fields, as `name: value`; then a title, the text, and `## Notes`, which are
  yours: a look-up never writes there. It can be changed with any editor, and the page shows it after the next scan. With the service, *Notes …* in the menu of an artist, an album or a show
  writes them there at once, and into a new file when there is none; notes that somebody changed in the file meanwhile are not written over.
- **Where it is:** in the folder of the artist, the album or the show. In `.qaudio/about/`, named after them as a folder would be, for one who has no folder of their own, and in a folder that is used where it lies.
- **What you changed stays.** qaudio knows what it wrote. A field or a text that is still the same follows a new answer; one that is different is yours for good; one that you took out stays out, and so
  does a whole file that you removed, until `qaudio lookup --again`. In a file that was there before qaudio wrote anything, only what is missing is added.
- **A file of your own** needs no look-up: write an `about.md`, wherever it is. Its field `artist`, `show`, or `album` with `artist`, says whom it is about; without them, the folder does. Of two about the
  same, the first is read, and the log names the other. One that cannot be read is named and left as it is.
- **Pictures:** `artist.jpg` or `show.jpg` beside `about.md`, or `.png` or `.webp`. One that you put there is never replaced, and has no credit line of another. An album without a cover, in its files or
  beside them, gets one from the Cover Art Archive as `cover.jpg`. In `.qaudio/about/` a picture has the name of the text beside it.
- **With the service a photo can be given on the page:** a picture file is dropped onto an artist or a show, or chosen with *Add a photo* or *Photo …* in the menu. It is written beside `about.md` as above,
  counts as put there by you, and shows at once. A JPEG, a PNG or a WebP is kept as it is; a GIF, a TIFF or a BMP becomes a JPEG; what cannot be read as a picture, or has more than 20 MB, is refused, and
  nothing is changed. When there is a photo already, the page asks first: the file of the one before is deleted.
- **Without a picture** the page shows, for an artist, the cover of an album of theirs that is here; without one, that of an album of theirs that was looked up (section 14); then the cover of an album of
  someone else that they are on; and only then the first letters of the name. Never that of a compilation: an album of many artists, or one that its tags call a compilation. Only a collection of an artist's own
  songs stands for them, when no other album of theirs is here.
- **Templates** say what is in the files and where the page shows it. qaudio's own can be replaced by a vault's: `.qaudio/templates/artist.md`, `album.md`, `show.md`, and `artist.html`, `album.html`,
  `show.html`. In the Markdown ones `{born}` stands for a value: a field or a paragraph whose value is not known is left out, and so is a heading with nothing under it. A field without a place in the HTML
  one is shown among the further facts.
