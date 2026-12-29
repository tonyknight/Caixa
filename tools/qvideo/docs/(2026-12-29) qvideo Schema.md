---
title: qvideo Schema
created: 2026-12-29
status: part of the Requirements approved on 2026-12-29
schema_version: 1
---

# qvideo Schema

The database qvideo keeps for a vault of videos: its tables, what every column means, and where each value comes from. Its
companion, `(2026-12-29) qvideo Rules.md` ("the Rules" below), says how files are filed, known, dated and kept in step, and how
their names are read.

It is written for a person who opens the database decades from now with any SQLite program, without qvideo. Any program may
read it. A program that wants to write keeps a vault of its own.

**The files are the truth.** The database can be deleted: the videos, the `about.md` files, the playlists and the readable
files in `.qvideo/` bring everything back (`qvideo rebuild`).

## Contents

1. [Names](#1-names)
2. [How values are written](#2-how-values-are-written)
3. [The tables at a glance](#3-the-tables-at-a-glance)
4. [The tables](#4-the-tables)
5. [Where a value comes from](#5-where-a-value-comes-from)
6. [The files beside the database](#6-the-files-beside-the-database)

---

## 1. Names

- Every table begins with `cx_`, so that it can be told apart from anything else in the file.
- **A column that begins with `cx_` holds what the file says of itself**, in its name or inside: `cx_title`, `cx_date`. One without it holds
  what qvideo found out or wrote down: `file_path`, `added_at`, `length_seconds`.
- Names are plain words. A number has its unit in its name: `length_seconds`, `file_size_bytes`.

## 2. How values are written

- **Text** is UTF-8 in the form NFC, without spaces around it. What is empty is NULL.
- **Moments** qvideo writes are in UTC: `2026-12-29T18:30:05.042Z`.
- **Dates of the videos** are written as far as they are known, `1994`, `1994-08` or `1994-08-14`, and never filled up. The time of day is
  beside them, as the clock where it was taken showed it, and how far that clock was from UTC when that is known: `18:30:05`, `+01:00`.
- **Files** are written from the vault's folder down, with `/` between folders and without one in front.
- **Fingerprints** are SHA-256 in 64 small hexadecimal digits. A picture is named by the first 16.
- **Yes and no** are 1 and 0; NULL is "the file does not say".

## 3. The tables at a glance

| Table | One row for |
|---|---|
| `cx_vault` | the vault: one row in all |
| `cx_import`, `cx_scan_history` | each time videos came in; each scan |
| `cx_video` | each video file |
| `cx_left` | each file that a scan looked into and left |
| `cx_name`, `cx_spelling` | each artist; each way an artist is written |
| `cx_credit` | each artist or guest of a video |
| `cx_genre`, `cx_video_genre` | genres |
| `cx_tag`, `cx_tag_spelling` | each person or subject of home videos; each way it is written |
| `cx_video_tag` | each tag of a video |
| `cx_value_source`, `cx_value_conflict` | where a value came from; what another place said |
| `cx_playlist`, `cx_playlist_entry` | the playlists, and what is in them |
| `cx_about`, `cx_portrait` | each text about an artist; each picture of one |
| `cx_listening`, `cx_play` | what the owner did with a video; each play |
| `cx_video_overview` | a view to look through with any SQLite program |

## 4. The tables

These statements make the tables, word for word (`src/qvideo/data/schema/1.sql`; a test compares them). A later version adds
its own below.

```sql
-- qvideo's database of a vault, version 1
-- Requires SQLite 3.37 or later (STRICT tables, generated columns).
-- Run on every open:  PRAGMA foreign_keys = ON;  PRAGMA journal_mode = WAL;

PRAGMA user_version = 1;

-- One row: facts about this vault.
CREATE TABLE cx_vault (
    vault_id          TEXT    NOT NULL PRIMARY KEY,        -- UUID, lowercase; the same as vault_id in vault.yaml
    schema_version    INTEGER NOT NULL,                    -- equals PRAGMA user_version
    created_at        TEXT    NOT NULL,                    -- UTC, ISO 8601 with Z
    created_by_app    TEXT    NOT NULL,                    -- the program's name: 'qvideo'
    created_by_version TEXT   NOT NULL,
    purpose           TEXT    NOT NULL,                    -- 'entertainment', 'home', or another purpose's name
    answers_said      TEXT    NOT NULL DEFAULT ''          -- what names.yaml and tags.yaml said when they were last followed, as JSON
) STRICT;

-- One row for each time videos came in.
CREATE TABLE cx_import (
    import_id         INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    import_uuid       TEXT    NOT NULL UNIQUE,
    started_at        TEXT    NOT NULL,                    -- UTC
    finished_at       TEXT,                                -- UTC; NULL while it runs, or when it was stopped
    how               TEXT    NOT NULL CHECK (how IN ('copy', 'move', 'in place', 'scan')),
    source            TEXT,                                -- the folder it came from, as given; NULL for a scan
    videos_added      INTEGER NOT NULL DEFAULT 0 CHECK (videos_added >= 0)
) STRICT;

-- One row for each video file.
CREATE TABLE cx_video (
    video_id          INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,   -- never used again, never worked out from the path

    -- The file
    file_path         TEXT    NOT NULL UNIQUE,             -- relative to the vault, '/' between folders, no '/' in front, NFC
    file_name         TEXT    NOT NULL,                    -- the last part of file_path
    file_type         TEXT    NOT NULL,                    -- the ending without its dot, in small letters: 'mp4'
    file_size_bytes   INTEGER NOT NULL CHECK (file_size_bytes >= 0),
    file_modified_at  TEXT    NOT NULL,                    -- UTC, up to 9 digits of a second, Z
    file_sha256       TEXT    NOT NULL CHECK (length(file_sha256) = 64),     -- of the whole file
    film_sha256       TEXT    NOT NULL CHECK (length(film_sha256) = 64),     -- of the picture and sound alone (Rules, section 3): what the video is known by
    film_bytes        INTEGER NOT NULL CHECK (film_bytes >= 0),              -- how long its film is: only what is as long can be the same
    came_as           TEXT    NOT NULL,                    -- where it was in the folder it came from, with that folder's name in front
    beside            TEXT    NOT NULL DEFAULT '[]',       -- the files that lie beside it and belong to it, as a JSON list of paths
    beside_stamp      TEXT    NOT NULL DEFAULT '',         -- their sizes and times when they were read

    -- Its life in the vault
    import_id         INTEGER REFERENCES cx_import (import_id) ON DELETE SET NULL,
    added_at          TEXT    NOT NULL,                    -- UTC
    last_seen_at      TEXT    NOT NULL,                    -- UTC: the last scan that found the file
    missing_since     TEXT,                                -- UTC: the first scan that did not; NULL: it is there
    reader_version    INTEGER NOT NULL,                    -- which version of qvideo's reader read it
    read_error        TEXT,                                -- why what is written in it could not be read

    -- What is inside
    container         TEXT    NOT NULL,                    -- 'mp4', 'mov', 'matroska', 'webm', 'avi', 'mpeg' ...
    picture_kind      TEXT    NOT NULL,                    -- 'h264', 'hevc', 'vp9', 'dvvideo' ...
    sound_kind        TEXT,                                -- 'aac', 'mp3', 'ac3' ...; NULL: it has no sound
    plays             TEXT    NOT NULL CHECK (plays IN ('yes', 'some', 'no')),   -- in every browser; in those that can; in none, or not to be relied on
    length_seconds    REAL    NOT NULL CHECK (length_seconds >= 0),
    width             INTEGER NOT NULL CHECK (width  > 0),   -- as it is shown: upright when it was held so
    height            INTEGER NOT NULL CHECK (height > 0),
    frame_rate        REAL,                                -- pictures a second
    bit_rate          INTEGER,                             -- bits a second, of the whole file
    loudness_measured_at TEXT,                             -- UTC; NULL: not yet, or not wanted in this vault
    loudness_lufs     REAL,                                -- EBU R 128, integrated; NULL also for silence
    loudest_peak_dbfs REAL,                                -- its loudest sample

    -- Its pictures, in .qvideo/stills, named by the first 16 digits of film_sha256
    still_made_at     TEXT,                                -- UTC; NULL: not yet
    still             TEXT,                                -- 'video': taken from it; else the picture beside it; NULL: there can be none
    strip_pictures    INTEGER NOT NULL DEFAULT 0 CHECK (strip_pictures >= 0),   -- how many small ones stand in its strip

    -- What it is
    cx_title          TEXT,
    cx_note           TEXT,                                -- what else its name says, such as 'Live'
    cx_caption        TEXT,                                -- a longer text
    cx_date           TEXT CHECK (cx_date GLOB '[0-9][0-9][0-9][0-9]*'),   -- 'YYYY', 'YYYY-MM' or 'YYYY-MM-DD', as far as it is known: when it came out, or was taken
    cx_time           TEXT CHECK (cx_time GLOB '[0-9][0-9]:[0-9][0-9]*'),  -- 'HH:MM' or 'HH:MM:SS', where it was taken
    cx_utc_offset     TEXT CHECK (cx_utc_offset GLOB '[+-][0-9][0-9]:[0-9][0-9]'),
    cx_year           INTEGER GENERATED ALWAYS AS (CAST(substr(cx_date, 1, 4) AS INTEGER)) VIRTUAL,
    cx_latitude       REAL CHECK (cx_latitude  BETWEEN  -90 AND  90),
    cx_longitude      REAL CHECK (cx_longitude BETWEEN -180 AND 180),
    cx_altitude       REAL,                                -- metres above the sea
    cx_place          TEXT,                                -- in words: 'Porto, Portugal'
    cx_camera_make    TEXT,
    cx_camera_model   TEXT,
    cx_stars          REAL CHECK (cx_stars BETWEEN 0 AND 5)   -- in the file; the owner's own are in cx_listening
) STRICT;

CREATE INDEX cx_video_by_film    ON cx_video (film_sha256);
CREATE INDEX cx_video_by_date    ON cx_video (cx_date, cx_time);
CREATE INDEX cx_video_by_import  ON cx_video (import_id);
CREATE INDEX cx_video_missing    ON cx_video (missing_since) WHERE missing_since IS NOT NULL;

-- Files a scan looked into and left, so that the next one need not open them again.
CREATE TABLE cx_left (
    file_path         TEXT    NOT NULL PRIMARY KEY,        -- relative to the vault
    file_size_bytes   INTEGER NOT NULL,
    file_modified_at  TEXT    NOT NULL,
    reader_version    INTEGER NOT NULL,
    reason            TEXT    NOT NULL                     -- 'no video', 'copy-protected', 'part of the photo IMG_2001.JPG'
) STRICT;

-- Artists, of a vault for entertainment.
CREATE TABLE cx_name (
    name_id           INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    name              TEXT    NOT NULL,                    -- as shown: the spelling used most, or the owner's choice
    name_key          TEXT    NOT NULL UNIQUE,             -- how names are compared (Rules, section 6)
    sort_name         TEXT    NOT NULL,                    -- its place in lists: 'Paper Lanterns, The'
    musicbrainz_id    TEXT,                                -- UUID, lowercase
    link              TEXT                                 -- pages elsewhere about them, a line for each (names.yaml)
) STRICT;
CREATE INDEX cx_name_by_musicbrainz ON cx_name (musicbrainz_id) WHERE musicbrainz_id IS NOT NULL;

-- Every way an artist is written, in a file or in names.yaml.
CREATE TABLE cx_spelling (
    spelling          TEXT    NOT NULL PRIMARY KEY,        -- exactly as written, trimmed
    name_id           INTEGER NOT NULL REFERENCES cx_name (name_id) ON DELETE CASCADE,
    uses              INTEGER NOT NULL DEFAULT 0 CHECK (uses >= 0)   -- credits written so
) STRICT;
CREATE INDEX cx_spelling_by_name ON cx_spelling (name_id);

-- Who made a video, and who is a guest on it.
CREATE TABLE cx_credit (
    video_id          INTEGER NOT NULL REFERENCES cx_video (video_id) ON DELETE CASCADE,
    role              TEXT    NOT NULL CHECK (role IN ('artist', 'guest')),
    position          INTEGER NOT NULL,                    -- from 1, in the order they are named
    name_id           INTEGER NOT NULL REFERENCES cx_name (name_id) ON DELETE CASCADE,
    spelling          TEXT    NOT NULL,                    -- as written here
    PRIMARY KEY (video_id, role, position)
) STRICT;
CREATE INDEX cx_credit_by_name ON cx_credit (name_id, role);

CREATE TABLE cx_genre (
    genre_id          INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    genre             TEXT    NOT NULL,                    -- as shown: the spelling used most
    genre_key         TEXT    NOT NULL UNIQUE              -- how genres are compared
) STRICT;

CREATE TABLE cx_video_genre (
    video_id          INTEGER NOT NULL REFERENCES cx_video (video_id) ON DELETE CASCADE,
    genre_id          INTEGER NOT NULL REFERENCES cx_genre (genre_id) ON DELETE CASCADE,
    PRIMARY KEY (video_id, genre_id)
) STRICT;
CREATE INDEX cx_video_genre_by_genre ON cx_video_genre (genre_id);

-- The tags of home videos: people, and everything else that has a name.
CREATE TABLE cx_tag (
    tag_id            INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    tag               TEXT    NOT NULL,                    -- as shown
    tag_key           TEXT    NOT NULL UNIQUE,             -- how tags are compared (Rules, section 7)
    kind              TEXT    CHECK (kind IN ('person', 'subject', 'none')),   -- 'none': no tag at all, the owner says; NULL: nobody has said yet
    said_by           TEXT    CHECK (said_by IN ('owner', 'file', 'program')),   -- who said so: tags.yaml, a field in a file, or people.json
    link              TEXT                                 -- a page elsewhere about them, a line for each
) STRICT;

CREATE TABLE cx_tag_spelling (
    spelling          TEXT    NOT NULL PRIMARY KEY,        -- exactly as written, trimmed
    tag_id            INTEGER NOT NULL REFERENCES cx_tag (tag_id) ON DELETE CASCADE,
    uses              INTEGER NOT NULL DEFAULT 0 CHECK (uses >= 0)
) STRICT;
CREATE INDEX cx_tag_spelling_by_tag ON cx_tag_spelling (tag_id);

CREATE TABLE cx_video_tag (
    video_id          INTEGER NOT NULL REFERENCES cx_video (video_id) ON DELETE CASCADE,
    position          INTEGER NOT NULL,                    -- from 1, in the order they are named
    tag_id            INTEGER NOT NULL REFERENCES cx_tag (tag_id) ON DELETE CASCADE,
    spelling          TEXT    NOT NULL,                    -- as written here
    said_as           TEXT    CHECK (said_as IN ('person', 'subject')),   -- what the field is for that names it; NULL: the file's name, which does not say
    category          TEXT,                                -- the levels above it in a nested tag: 'People|Family'
    PRIMARY KEY (video_id, position)
) STRICT;
CREATE INDEX cx_video_tag_by_tag ON cx_video_tag (tag_id);

-- Where each value came from.
CREATE TABLE cx_value_source (
    video_id          INTEGER NOT NULL REFERENCES cx_video (video_id) ON DELETE CASCADE,
    field             TEXT    NOT NULL,                    -- a column of cx_video, or 'artist', 'guest', 'tag', 'genre'
    source_tag        TEXT    NOT NULL,                    -- the tag's name, or 'file name', or 'folder'
    PRIMARY KEY (video_id, field)
) STRICT;

-- Values that were not used because another place was asked first, and that say something else.
CREATE TABLE cx_value_conflict (
    video_id          INTEGER NOT NULL REFERENCES cx_video (video_id) ON DELETE CASCADE,
    field             TEXT    NOT NULL,
    source_tag        TEXT    NOT NULL,
    losing_value      TEXT    NOT NULL,
    PRIMARY KEY (video_id, field, source_tag)
) STRICT;

-- The files in Playlists/.
CREATE TABLE cx_playlist (
    playlist_id       INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    file_path         TEXT    NOT NULL UNIQUE,             -- relative to the vault
    file_sha256       TEXT    NOT NULL CHECK (length(file_sha256) = 64),
    title             TEXT    NOT NULL,
    creator           TEXT,
    annotation        TEXT,
    query             TEXT,                                -- of a playlist that keeps itself up to date; its entries are not kept
    sort              TEXT                                 -- and the order it shows them in
) STRICT;

CREATE TABLE cx_playlist_entry (
    playlist_id       INTEGER NOT NULL REFERENCES cx_playlist (playlist_id) ON DELETE CASCADE,
    position          INTEGER NOT NULL,                    -- from 1
    video_id          INTEGER REFERENCES cx_video (video_id) ON DELETE SET NULL,   -- NULL: not in the vault
    title             TEXT,                                -- as the file says; the same for those below
    creator           TEXT,
    length_seconds    REAL,
    location          TEXT,
    identifier        TEXT,
    PRIMARY KEY (playlist_id, position)
) STRICT;
CREATE INDEX cx_playlist_entry_by_video ON cx_playlist_entry (video_id);

-- The about.md files of artists.
CREATE TABLE cx_about (
    about_id          INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    name_id           INTEGER NOT NULL REFERENCES cx_name (name_id) ON DELETE CASCADE,
    file_path         TEXT    NOT NULL UNIQUE,             -- relative to the vault
    file_sha256       TEXT    NOT NULL CHECK (length(file_sha256) = 64),
    fields            TEXT    NOT NULL,                    -- the facts at the top, as JSON
    body              TEXT    NOT NULL,                    -- the text, as Markdown
    notes             TEXT    NOT NULL                     -- the owner's own words, as Markdown
) STRICT;
CREATE INDEX cx_about_by_name ON cx_about (name_id);

-- Pictures of artists: artist.jpg in their folder, or in .qvideo/about.
CREATE TABLE cx_portrait (
    file_path         TEXT    NOT NULL PRIMARY KEY,        -- relative to the vault
    name_id           INTEGER NOT NULL UNIQUE REFERENCES cx_name (name_id) ON DELETE CASCADE,
    file_size_bytes   INTEGER NOT NULL,
    file_modified_at  TEXT    NOT NULL,
    picture           TEXT                                 -- in .qvideo/stills, by the start of its SHA-256; NULL: it cannot be read
) STRICT;

-- What the owner did with a video. Kept by its film, so it outlives the file's name, its tags and this database
-- (listening.json has the same).
CREATE TABLE cx_listening (
    film_sha256       TEXT    NOT NULL PRIMARY KEY CHECK (length(film_sha256) = 64),
    added_at          TEXT,                                -- UTC: when another program had it first
    plays             INTEGER NOT NULL DEFAULT 0 CHECK (plays >= 0),   -- those another program counted
    last_played_at    TEXT,                                -- UTC
    stars             REAL    CHECK (stars BETWEEN 0 AND 5),
    stars_given_at    TEXT,                                -- UTC: when they were given in qvideo; NULL: another program told them
    place_seconds     REAL    CHECK (place_seconds >= 0),  -- where to go on
    place_at          TEXT                                 -- UTC: when it was left there
) STRICT;

-- Every play qvideo's service saw (plays/<year>.jsonl has the same).
CREATE TABLE cx_play (
    film_sha256       TEXT    NOT NULL CHECK (length(film_sha256) = 64),
    played_at         TEXT    NOT NULL,                    -- UTC
    PRIMARY KEY (film_sha256, played_at)
) STRICT;

-- Every scan, also those that found nothing new.
CREATE TABLE cx_scan_history (
    scan_id           INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    started_at        TEXT    NOT NULL,
    finished_at       TEXT,
    import_id         INTEGER REFERENCES cx_import (import_id) ON DELETE SET NULL,   -- when it added videos
    videos_added      INTEGER NOT NULL DEFAULT 0,
    videos_changed    INTEGER NOT NULL DEFAULT 0,
    videos_moved      INTEGER NOT NULL DEFAULT 0,
    videos_missing    INTEGER NOT NULL DEFAULT 0,
    videos_found_again INTEGER NOT NULL DEFAULT 0,
    files_failed      INTEGER NOT NULL DEFAULT 0
) STRICT;

-- For people who look through the database with any SQLite program.
CREATE VIEW cx_video_overview AS
SELECT
    v.video_id,
    v.file_path,
    v.cx_title,
    (SELECT group_concat(c.spelling, '; ') FROM cx_credit c WHERE c.video_id = v.video_id)                       AS artists,
    (SELECT group_concat(t.tag, '; ') FROM cx_video_tag vt JOIN cx_tag t USING (tag_id)
      WHERE vt.video_id = v.video_id AND t.kind = 'person')                                                      AS people,
    (SELECT group_concat(t.tag, '; ') FROM cx_video_tag vt JOIN cx_tag t USING (tag_id)
      WHERE vt.video_id = v.video_id AND t.kind IS NOT 'person' AND t.kind IS NOT 'none')                                                AS other_tags,
    v.cx_date,
    v.cx_time,
    v.cx_place,
    v.length_seconds,
    coalesce(l.plays, 0) + (SELECT count(*) FROM cx_play p WHERE p.film_sha256 = v.film_sha256)                  AS plays,
    l.stars,
    v.missing_since IS NOT NULL                                                                                  AS is_missing
FROM cx_video v
LEFT JOIN cx_listening l USING (film_sha256);
```

## 5. Where a value comes from

The places are asked in the order they stand here, from left to right. The first that says something is used; one that says something
else is kept in `cx_value_conflict`. How a name is read is in the Rules, sections 4 and 5.

**In a vault for entertainment**

| Value | From |
|---|---|
| `artist`, `guest` | the file's name, `ItemList:Artist`, `Matroska:Artist`, `Keys:Artist`, the folder it came from |
| `cx_title` | the file's name when it has the form of the Rules, section 4, `ItemList:Title`, `Matroska:Title`, `Keys:Title`, the file's name as it is |
| `cx_note` | the file's name |
| `cx_date` | the file's name, `ItemList:ContentCreateDate`, `Matroska:DateReleased`, `Keys:Year` |
| `genre` | `ItemList:Genre`, `Matroska:Genre`, `Keys:Genre` |

**In a vault for home videos**

| Value | From |
|---|---|
| `cx_date`, `cx_time`, `cx_utc_offset` | the file's name; `Keys:CreationDate`, `ItemList:ContentCreateDate`, `UserData:DateTimeOriginal`, `QuickTime:CreateDate` (in UTC), `EXIF:DateTimeOriginal`, `XMP-exif:DateTimeOriginal`, `H264:DateTimeOriginal`, `DV:DateTimeOriginal`, `RIFF:DateTimeOriginal`, `RIFF:DateCreated`; the folder it came from (Rules, section 6) |
| `cx_title` | what stands outside the brackets in the file's name, `XMP-dc:Title`, `Keys:Title`, `ItemList:Title` |
| `tag`, a person or a subject | the brackets in the file's name |
| `tag`, a person | `XMP-iptcExt:PersonInImage`, `XMP-mediapro:People`, the names in `XMP-mwg-rs:RegionInfo` and `XMP-MP:RegionInfoMP`, and nested tags under a level that means people |
| `tag`, a subject | `XMP-dc:Subject`, `Keys:Keywords`, `ItemList:Keyword`, and every other nested tag: `XMP-lr:HierarchicalSubject`, `XMP-digiKam:TagsList` |

**In both**

| Value | From |
|---|---|
| `cx_caption` | `XMP-dc:Description`, `Keys:Description`, `ItemList:LongDescription`, `ItemList:Description` |
| `cx_latitude`, `cx_longitude`, `cx_altitude` | `Keys:GPSCoordinates`, `UserData:GPSCoordinates`, `ItemList:GPSCoordinates`, `XMP-exif:GPSLatitude` with `XMP-exif:GPSLongitude` |
| `cx_place` | `XMP-iptcCore:Location`, `XMP-photoshop:City`, `XMP-photoshop:State`, `XMP-photoshop:Country`; else `Keys:LocationName` |
| `cx_camera_make`, `cx_camera_model` | `Keys:Make` and `Keys:Model`, `UserData:Make` and `UserData:Model`, `XMP-tiff:Make` and `XMP-tiff:Model`, `EXIF:Make` and `EXIF:Model` |
| `cx_stars` | `XMP-xmp:Rating`, `Keys:UserRating` |
| `cx_year` | worked out from `cx_date` |
| `container`, `picture_kind`, `sound_kind`, `length_seconds`, `width`, `height`, `frame_rate`, `bit_rate` | FFmpeg's reader |

An XMP file beside a video says the same things, and is asked before the file itself. In `source_tag` its tags have `beside: ` in front.
Without exiftool, which only home videos need, FFmpeg reads artist, title, date and genre of a music video.

**Never read,** as only the tags above are asked for: the name and account of the person who bought a video (`apID`, `ownr`, `atID`, `cnID` and the like).

## 6. The files beside the database

All are in `.qvideo/`, and a person can read them. Those marked * are the truth, and are never made again from the database.

| File | What it is |
|---|---|
| `README.txt` | what this folder is, for whoever finds it |
| `vault.yaml` * | the settings, each with what it means |
| `purpose.yaml` * | what the vault is for: how names are read, files are filed, and what the page shows |
| `names.yaml` * | in a vault for entertainment: which spellings are one artist, and which are not |
| `tags.yaml` * | in a vault for home videos: who is a person, what is a subject, and which spellings are one |
| `people.json` | written by another program, such as Caixa: whom it knows, their pages, and the way back |
| `imports.jsonl` * | when each video came in, with which import, and what the folder it came from was called: a line for each |
| `data/qvideo.db` | this database |
| `listening.json` * | the same as `cx_listening` |
| `plays/<year>.jsonl` * | the same as `cx_play`, a line for each |
| `found/` * | what MusicBrainz and the others answered, one file for each artist |
| `about/` * | texts about an artist who has no folder of their own |
| `templates/` * | the vault's own templates, if any |
| `stills/` | the stills and strips of the videos, and pictures of artists in two sizes |
| `page/` | the page's scripts and data |
| `logs/` | a table for each import and scan |
| `lock` | held by the qvideo that is working on the vault |
