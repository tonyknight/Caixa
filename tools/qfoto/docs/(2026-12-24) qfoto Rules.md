---
title: qfoto Rules
created: 2026-12-24
status: approved with the Requirements, 2026-12-24
---

# qfoto Rules

How qfoto treats photos and videos: where files go and what they are called, how dates are read, how
a library is kept in step with its files, and how thumbnails are made. Its companion,
`(2026-12-24) qfoto Schema.md` ("the Schema"), defines the database and which metadata tag each value
comes from.

*Must* means required. What the first version covers is decided in the Requirements; where a feature
is in, these are its rules.

## Contents

1. [Principles](#1-principles)
2. [Folders and file names](#2-folders-and-file-names)
3. [Collisions and duplicates](#3-collisions-and-duplicates)
4. [Reading dates](#4-reading-dates)
5. [Taking files in](#5-taking-files-in)
6. [Keeping the library in step](#6-keeping-the-library-in-step)
7. [Thumbnails](#7-thumbnails)
8. [Reading metadata](#8-reading-metadata)
9. [Writing metadata](#9-writing-metadata)
10. [Test cases](#10-test-cases)

---

## 1. Principles

When a rule seems to conflict with a principle, the principle wins.

- **Existing files are never touched implicitly.** Re-filing, renaming or rewriting metadata in a
  library is an explicit action the user starts, with a preview and a log. There is one exception: a
  scan files an undated photo that has gained a date (section 6).
- **Metadata is the truth; paths are presentation.** Nothing is ever worked out from a folder or file
  name. A library filed under any other scheme must index just as well.
- **No silent outcomes.** Every file ends as exactly one of: transferred, skipped (with a reason) or
  failed (with an error). The summary and the log show all three.
- **Repeatable.** The same files and settings give the same names, rows and thumbnails. Running
  anything again is safe.
- **Files a browser can show.** A photo browsers can show (JPEG, PNG, WebP, GIF) is copied byte for
  byte. HEIC, camera RAW and TIFF, which most cannot, come in as a JPEG, and the original is left where
  it was. The library never holds a HEIC, RAW or TIFF it took in.
- **EXIF, IPTC and XMP agree.** Whatever writes metadata updates all three; whatever reads it merges
  them in one documented order.

## 2. Folders and file names

```text
<Master Folder>/<year>/<month>/<file name>
<Master Folder>/Undated/<original file name>
```

| Setting | Value | Result |
|---|---|---|
| `tree_style` | `extended` (default) | `2023/7 - July/` (the number is not zero-padded) |
| | `simple` | `2023/July/` |
| `naming` | `date` (default) | `(2023-07-04) 18-30-05 [042].JPG` |
| | `original` | the file's own name, in its dated folder |

- The year is the **calendar** year, never a week-based year: 30 December 2024 is filed in `2024`.
- Month names follow the library's `month_language` (default English), never the computer's language.
  When a folder that already has month folders is first opened, qfoto proposes the language it finds
  and asks.
- The extension is kept as it was, including its case.
- The date always decides the folder. `naming` decides only the file name.
- A photo with no `DateTimeOriginal` is filed by the next date in the Schema's order (6.2), so its folder
  and its date in the database never disagree. Only a photo with none of them is undated.
- A date that is only partly known names only what is known: `1975/(1975) <original name>`, and
  `2019/7 - July/(2019-07) <original name>`.
- An undated file keeps its original name whatever `naming` says.
- A video follows the same settings unless the config has an override for videos.

**The three digits in brackets** separate photos taken in the same second. They are always three
digits, `[000]` to `[999]`.

1. A recorded sub-second is read as a decimal fraction: keep the first three digits and pad on the
   right. `5` → `[500]`, `05` → `[050]`, `123` → `[123]`, `1234` → `[123]`, `0` → `[000]`.
   It comes from `SubSecTimeOriginal`, else a fraction in the date itself, else the XMP date's
   fraction.
2. With none recorded, they come from the photo's **original fingerprint** (section 6): the first 4
   bytes of the SHA-256, read as a big-endian unsigned integer, modulo 1000. In Python:

   ```python
   int(original_sha256[:8], 16) % 1000
   ```

   An empty file gives `[610]`; the three bytes `abc` give `[319]`. The same photo therefore always
   gets the same name, so importing it again finds the first copy.
3. They are presentation only. The database records whether the time really has sub-seconds, and
   nothing reads them back from the name.

## 3. Collisions and duplicates

- If the name is taken, the file becomes `<stem> N.<ext>`, with N the lowest free number from 2. Names
  are compared without regard to case on volumes that work that way.
- The name must be claimed **atomically** (an exclusive create, or a rename that never replaces), and
  the next number tried on failure, so that parallel workers never overwrite each other.
- **Duplicates are skipped** by default (`duplicates: skip`), and reported as "skipped: duplicate of
  <path>". Two checks find them:
  1. **In the destination folder.** With date names, every file whose name has the same date and time
     to the second and the same extension is compared, whatever its brackets or number: size first,
     then content. With original names, `<stem>.<ext>` and every `<stem> N.<ext>` are compared.
  2. **Anywhere in the library.** The file's SHA-256 is looked up among the original fingerprints of
     the photos present. A match is "already in the library as <path>", with "(in the trash)" when it
     is trashed. This finds a photo that has been edited, redated or converted since it first came
     in. A match with a photo marked missing is placed, and the next scan reattaches it.
- When files are moved rather than copied, section 5 says when a duplicate's source may be removed.

## 4. Reading dates

One parser reads every date. It returns the local date and time, the fraction, the UTC offset if
there is one, and the **precision** (year, month, day, minute, second or sub-second). It accepts:

| Form | Example |
|---|---|
| EXIF, with an optional fraction and offset | `2023:07:04 18:30:05`, `2023:07:04 18:30:05.12+02:00` |
| ISO 8601 / XMP, including partial dates | `2023-07-04T18:30:05`, `2023-07`, `1975` |
| IPTC date and time | `20230704` with `183005+0200` |

- All zeros, blanks, a month or day of `00`, and impossible dates mean **no date**.
- Parsing never depends on the computer's language or time zone.
- The time stored is the time the camera showed. It is never converted to UTC. The offset is stored
  beside it when it is known.
- A partial date keeps its precision. A scan dated `1975` is never shown as 1 January 1975.
- For photos, the sources and their order are in the Schema, section 6.2: EXIF, then IPTC, then XMP.
- For videos:
  1. `QuickTime:CreationDate`, which has an offset: its local time and offset are used;
  2. `QuickTime:CreateDate`, which is in UTC: turned into local time with the zone recorded in the video,
     else the library's `time_zone`, so the result does not depend on the computer. This clock counts from the
     beginning of 1904: a date in that year means that it was never set, and is **no date**;
  3. an EXIF or XMP `DateTimeOriginal`;
  4. otherwise the video is undated.

## 5. Taking files in

**Whose library it is.** A library is changed only by the program that made it, which its database names
(`cx_library.created_by_app`). qfoto looks there before it writes anything, a lock too. It refuses a library
of another program, and a `.qfoto` folder that has something in it and no `library.yaml`, unless that is
only what qfoto itself had begun when it was stopped.

**What is taken.**

- Folders are read all the way down. Anything with a name starting with `.` anywhere in its path, and
  macOS packages such as `.photoslibrary`, are skipped.
- An XMP sidecar next to a photo (`IMG_1.xmp` or `IMG_1.JPG.xmp`) belongs to that photo.
- Whether a file is a photo or a video is decided by its content, not only its extension.
- Files that are no photos or videos are left where they are, and nothing is said of them: only the log lists
  them. What is left and does concern photos is counted and said, with the reason: a photo or video of a kind
  that is not taken in, a RAW whose JPEG is, another program's photo library, a photo that cannot be opened. A
  run that takes in nothing still shows a summary.

**In what order**, for each file:

1. copy the file into the library folder's `incoming/`, or convert it there;
2. check the copy's hash against the source's;
3. read the metadata from the copy, and make the thumbnails;
4. claim the destination name, which needs the date, and put the copy there in the same step;
5. write the database rows in one transaction;
6. when moving, remove the original.

If a step fails, what the earlier steps made is removed. After a power cut, the next import empties
`incoming/`, and recognizes a photo that has its place and not yet its rows. One file's failure never stops the others,
and progress always finishes.

- A file whose metadata cannot be read is treated as undated, goes to `Undated/`, and is reported as
  "metadata unreadable". Only a file that cannot be read at all has failed.
- **HEIC, camera RAW (DNG, CR2, CR3, NEF, ARW and others) and TIFF are converted to JPEG** and the JPEG
  is what the library holds: full size, quality 95, upright, with the photo's own colour profile. It
  carries across all the metadata exiftool can write, has the `.jpg` extension wherever it is filed, is
  recorded as a conversion, and carries the source's hash as its original fingerprint, so the same file
  taken in again is recognized. The summary says how many originals were left behind, and where.
- **A RAW** gives the full-size JPEG the camera put inside it, when there is one. Otherwise it is
  developed with `rawpy`, if installed; without it the file is left where it is and reported.
- **Of a RAW and JPEG pair** (the same name in the same folder), only the camera's JPEG is taken.
- **A Live Photo** is a photo and a video, and both come in, each filed by its own date. The video is the
  photo's **clip**: it is seen and played with its photo, and is not counted as a video. It is known by
  the mark the phone writes into both, which a conversion to JPEG keeps. Where one of them has lost the
  mark, a video is a clip when it had the photo's name in the photo's folder, was taken within four
  seconds of it, and lasts no more than four seconds. In doubt it is a video. Of an import, the photos
  come first and then the videos. What only the name said is also written to `.qfoto/data/clips.json`,
  for a rebuild.
- **A library may take in no videos** (`videos: false` in its settings; also for one import). An import then
  only looks at a video, where it is, to see whether it is the clip of a photo that is there. If not, it is
  left, and the summary says how many were. One that the library has from before is a duplicate, as ever. When
  moving, a sidecar that a photo shares with a video that is left stays, too. A scan and a rebuild do the same in the Master Folder. Videos that
  the library has already stay in it.
- **Videos can go to another program.** Its files are moved first; then the library forgets those that are
  not there any more, takes them out of its albums, and removes an album that had nothing else. Their
  original fingerprints are written to `.qfoto/data/given.json`, so that putting an older state back (after
  an undo) does not bring them back.
- If the metadata reader's output for a batch cannot be understood, the files are read one by one. If
  the reader is missing, that is reported once, as a setup problem.

**Copy or move.** Copying is the default (`handling: copy`), and never changes the source. Moving
(`handling: move`) is always the user's choice, and is made safe this way:

- A move is a copy, a check that the copy holds the same bytes, the database rows, and only then the
  removal of the original. If it stops part way, every photo is still in at least one place.
- A duplicate's original is removed only after its bytes are compared with the copy already kept. When
  the kept photo has been changed since it came in, the bytes differ, so the original stays and is
  reported.
- A HEIC, RAW or TIFF original is never removed, even in a move: the library holds a JPEG of it, not its
  bytes.
- A photo's sidecar moves with it. Skipped, unsupported and failed files stay where they are, and so
  do the source's folders.
- Nothing is removed from inside a `.zip`.
- The user is told before it starts that the library will hold the only copy, and the log records
  where each file came from.

In Caixa, an import that moved its photos **cannot be undone** by the usual undo, which removes the
files an import brought in: the box holds the only copy. Imports of organized PDFs already work this
way.

**The log** is a CSV file (RFC 4180, UTF-8) with the columns
`timestamp,source,action,destination,renamed,outcome,reason,sha256`. `outcome` is `transferred`,
`skipped` or `failed`; timestamps are ISO 8601 with an offset.

**Giving undated files a date.** The user picks a date, and optionally a step between files. The date
is written into the files' metadata **first**, and then they are filed the normal way, so that the
folder, the name and the metadata always agree. The photo leaves `Undated/` for its place in the dated
folders.

## 6. Keeping the library in step

A photo's identity is its `photo_id`. Its path is only where it is now.

**A scan** compares the files with the database by path:

| Found | Then |
|---|---|
| same size and modification time | unchanged |
| size or time differs, same hash | update the time only |
| size or time differs, different hash | **modified**: update the same row; read the metadata and make the thumbnails again |
| new path, hash matches a missing photo | **moved**: update the path, keep everything |
| new path, original fingerprint matches a photo not at its path | **moved or restored**: the same, and read its metadata again |
| new path otherwise | a **new** photo |
| path gone | mark it missing; **never delete** it |

- **A photo in `Undated/` that has gained a date**, in any program, is filed in its place in the dated
  folders. Only where the library's `file_undated` is on.
- **A video that an earlier qfoto filed under 1904**, by a clock that was never set, goes where it belongs in the same way:
  to `Undated/`, or by the next date it has, under the name it came with, as far as the logs still say it. A scan moves no other file.
- A HEIC, RAW or TIFF found already in the Master Folder is indexed and left alone. The gallery shows its
  large thumbnail.
- Albums and everything else attached to a photo survive edits, renames and moves.
- A missing photo keeps its row, albums and thumbnails until the user chooses "remove missing photos".
  The drive may only be unplugged.
- A new file whose original fingerprint matches a photo that *is* present is added as its own photo.
- Trash is the user's choice, and separate from missing.
- An import is recorded only when photos were added; every scan is recorded.

**The original fingerprint** is the SHA-256 of a photo's bytes as they first arrived. Editing,
redating, moving or converting never changes it.

- A new photo takes the value in its XMP if there is one, else its own hash.
- The first time qfoto changes a file, the same write adds the XMP property `OriginalSHA256`
  (namespace `https://qroma.net/ns/original/1.0/`, prefix `qmorig`), unless the file already has it.
  A conversion writes the source's hash. For a type that cannot be written, it goes in the sidecar.
- A file that was never changed carries nothing: its bytes are its original.
- Once another program has edited a file, only the database knows its original. Those few are also
  written, after each scan, to `.qfoto/data/originals.json`.
- A library rebuilt from its files recovers the originals from the files and from that list.

**Reading again.** Metadata and thumbnails have separate states, each with the version that made it.
Metadata is read again when the file or its sidecar changed, or the reader is newer. Thumbnails are
made again when the file changed, or their specification is newer. A photo that failed is retried only
when its file changes, not at every start.

## 7. Thumbnails

This is version 3 of the specification (`thumbnail_spec_version = 3`). In version 2 the small one was 250 px
at quality 0.4.

| | Large | Small |
|---|---|---|
| Longest side | 1080 px, or the original's if smaller | 400 px, or the original's if smaller |
| Made from | the original | the large thumbnail |
| JPEG quality | 0.7 | 0.55 |

Both are upright (the orientation applied to the pixels, and `Orientation` 1), in 8-bit sRGB with its
profile, on white where the picture was see-through, resampled at high quality, and carry **no other
metadata**, so no location leaks from them. They are for quick browsing: the detail view opens the
original.

- The path is the photo's path with `.jpg` **added** to the full file name, so `IMG_1.HEIC` and
  `IMG_1.JPG` never share a thumbnail (Schema, section 8).
- When a photo moves, its thumbnails move with it. When it is modified, they are made again in place.
- If the name would be longer than 255 bytes, it is cut at a character boundary, ends in
  `~<photo id>.jpg`, and is stored in the photo's row.
- After a full scan, thumbnails that belong to no photo, and empty thumbnail folders, are removed.

## 8. Reading metadata

- All of EXIF, IPTC, embedded XMP and XMP sidecars are read for every photo.
- Which tag feeds which column, and in what order, is **data** (`cx_value_sources.json`, from the
  Schema, section 6), not code.
- `exiftool -j -G1 -struct -n -api QuickTimeUTC=1` is the reference reader. Another reader may be used
  if it gives the same results on the same test cases.
- Text is trimmed, stripped of NUL padding and normalized to Unicode NFC.
- Every value records the tag it came from, and values that disagreed with it are kept (Schema,
  section 5.9).
- A failure in one source is recorded, and the others are still used.
- Empty or malformed face regions are skipped and noted, never fatal.

## 9. Writing metadata

- EXIF, IPTC and XMP are written together, without re-encoding the picture.
- Camera facts (make, model, serial number, lens, software) are preserved, never edited.
- Nested tags are written from one tree: `|` between levels for `lr:hierarchicalSubject` and
  `mediapro:CatalogSets`, `/` for `digiKam:TagsList` and `MicrosoftPhoto:LastKeywordXMP`. A separator
  inside a name is escaped.
- Face regions are written in both the MWG and the Microsoft form. The Microsoft rectangle is
  `x − w/2, y − h/2, w, h` of the MWG area. Each must be read back to confirm it is not empty.
- XMP coordinates use the standard form (`38,43.475940N`). The map datum and GPS version are written
  only with coordinates.
- The UTC offset is written when it is known, and left out when it is not.

## 10. Test cases

These are kept as data files, so any program that follows these rules can use the same ones. All are
synthetic.

| Case | Expected |
|---|---|
| Taken `2023:07:04 18:30:05`, sub-second `042` | `2023/7 - July/(2023-07-04) 18-30-05 [042].JPG` |
| the same, sub-second `5` | `… [500].JPG` |
| the same, no sub-second, fingerprint starting `ba7816bf` | `… [319].JPG` |
| Taken `2024:12:30 10:00:00`, sub-second `0` | `2024/12 - December/(2024-12-30) 10-00-00 [000].<ext>` |
| `month_language: de` | `2023/7 - Juli/` |
| No date, or `0000:00:00 00:00:00` | `Undated/<original name>` |
| A video whose `QuickTime:CreateDate` is in 1904 | `Undated/<original name>` |
| Dated only `1975`, named `scan.jpg` | `1975/(1975) scan.jpg` |
| Dated only `2019-07`, named `scan.jpg` | `2019/7 - July/(2019-07) scan.jpg` |
| A photo in `Undated/` given a date, then a scan | in its dated folder, same `photo_id` |
| Five different files with one name | `x.jpg`, `x 2.jpg` … `x 5.jpg` |
| The same file twice | one transferred, one skipped as a duplicate |
| A keyword added to a photo, then its original imported again | skipped as already in the library |
| 50 files with one name, 10 workers | none lost |
| A photo in two albums is edited | same `photo_id`, still in both, new thumbnails |
| A photo is renamed | same `photo_id`; its thumbnails move |
| A move is stopped half way | every photo is in the library, at its source, or both |
| The library's drive is unplugged, then scanned | nothing deleted |
| 4032 × 3024 with orientation 6 | an upright 810 × 1080 large thumbnail, no location in it |
| 800 × 600 | an 800 × 600 large thumbnail |
| `IMG_1.JPG` and `IMG_1.HEIC` together | two different thumbnails |
| A different caption in each source | the `dc:description` one wins; the others are kept as conflicts |
| Any of the above under other system languages and time zones | the same result |

The parser has its own table of at least 20 date strings, valid and invalid.
