---
title: qfoto Schema
created: 2026-12-24
status: approved with the Requirements, 2026-12-24
schema_version: 4
---

# qfoto Schema

The database qfoto keeps for a photo library: its tables, what every column means, and which
metadata tag each value comes from. Its companion, `(2026-12-24) qfoto Rules.md`, says how photos are
named, dated, scanned and given thumbnails ("the Rules" below).

It is a library meant to last, so the schema is written to be understood by a person who opens the
database with any SQLite tool decades from now, without qfoto or its source code. Any program may
implement it. Each program keeps its own library folder and database, and does not write into
another's.

## Contents

1. [Naming rules](#1-naming-rules)
2. [Value formats](#2-value-formats)
3. [The tables at a glance](#3-the-tables-at-a-glance)
4. [DDL (normative)](#4-ddl-normative)
5. [Table and column reference](#5-table-and-column-reference)
6. [Where each value comes from](#6-where-each-value-comes-from)
7. [The 67 required tags, traced](#7-the-67-required-tags-traced)
8. [Files next to the database](#8-files-next-to-the-database)
9. [The library config](#9-the-library-config)
10. [Conformance checks](#10-conformance-checks)
11. [Settled questions](#11-settled-questions)

---

## 1. Naming rules

Names are plain and user-friendly: a `cx_` prefix, then the name of the value, with no
esoteric abbreviations.

- **Every table name starts with `cx_`**: `cx_photo`, `cx_album`,
  `cx_keyword`. A person can tell the archive's tables apart from anything
  else in the file.
- **Every column that holds a value read from the photo's metadata starts
  with `cx_`**, followed by a plain name for the tag: `cx_caption`,
  `cx_camera_model`, `cx_date_taken`, `cx_city`.
- **Columns the app keeps for itself have no prefix**: `photo_id`,
  `file_path`, `added_at`, `missing_since`. So `cx_` on a column means "this
  came from the photo", and no prefix means "the app recorded this".
- Names are lowercase `snake_case` English words. Abbreviations are avoided
  unless they are what people actually say: `id`, `iso`, `gps`, `utc`,
  `sha256`. Units are in the name when a number has one:
  `cx_altitude_meters`, `cx_exposure_seconds`, `file_size_bytes`.
- The name says what the value *is*, not which standard holds it.
  `cx_date_taken`, not `DateTimeOriginal`; `cx_state_province`, not
  `Province-State`. Section 6 and section 7 map every name back to its tags.
- Enumerated values are lowercase words stored as text (`'photo'`,
  `'video'`, `'pending'`), never numeric codes. Every one is listed in a
  `CHECK` constraint.

## 2. Value formats

These hold for every table. They are chosen so the database stays readable
with any SQLite tool.

| Kind of value | Format | Example |
|---|---|---|
| Text | UTF-8, Unicode NFC, trimmed of leading and trailing white space and NUL padding | `Lisbon` |
| Times the app records (`*_at`, `missing_since`) | UTC, ISO 8601, `Z` suffix, milliseconds or finer | `2026-12-09T14:03:22.517Z` |
| File modification time | UTC, ISO 8601, up to 9 fractional digits, `Z` | `2025-06-01T08:00:00.123456789Z` |
| Date taken | local wall-clock time with **no zone**, at the precision recorded; the offset is a separate column | `2023-07-04T18:30:05.120` plus `+02:00` |
| UTC offset | `±HH:MM` | `-08:00` |
| Paths | relative to the library root, `/` separators, no leading `/`, NFC (a file whose own name is written otherwise, on a disk that tells the two apart, keeps its name, or it could not be opened) | `2023/7 - July/(2023-07-04) 18-30-05 [120].HEIC` |
| Booleans | `INTEGER` 0 or 1, with a `CHECK` | `0` |
| Hashes | lowercase hexadecimal SHA-256 of the whole file | `9f86d081…` (64 characters) |
| Coordinates | signed decimal degrees, WGS-84; south and west negative | `38.7223`, `-9.1393` |
| Ids | `INTEGER PRIMARY KEY AUTOINCREMENT`; never reused after a delete | `42` |

Every table is `STRICT`, so SQLite rejects a value of the wrong type. That
needs **SQLite 3.37 or later**. qfoto must check `sqlite_version()` at start and
refuse to open a library with an older SQLite.

The connection settings on every open:

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
```

`PRAGMA user_version` holds the schema version: 3 for this document. Version 1 is the section 4 DDL;
version 2 adds section 4.1, version 3 section 4.2, and version 4 section 4.3.

## 3. The tables at a glance

```
cx_library ─ one row about this database

cx_import ──< cx_photo >── cx_photo_status        (1:1, processing state)
                 │  ├──< cx_sidecar                (XMP sidecar files)
                 │  ├──< cx_photo_keyword >── cx_keyword
                 │  ├──< cx_photo_tag ─────>── cx_tag ─┐ (tree: parent_tag_id)
                 │  ├──< cx_photo_person ──>── cx_person
                 │  ├──< cx_face_region ───>── cx_person (optional)
                 │  ├──< cx_value_source         (which tag each value came from)
                 │  ├──< cx_value_conflict       (values that lost, and differ)
                 │  └──< cx_album_photo >── cx_album ─┐ (tree: parent_album_id)
                 │
cx_scan_history ── every scan, with counts

cx_photo_overview ─ read-only view: one row per photo with keywords, people and albums as text
```

| Table | One row per | Holds |
|---|---|---|
| `cx_library` | library | library id, schema version, who created it |
| `cx_photo` | photo or video file | the file, its life cycle, and every single-valued metadata value |
| `cx_photo_status` | photo | whether metadata and thumbnails are done, failed or pending |
| `cx_sidecar` | XMP sidecar file | path and change facts of a sidecar merged into a photo |
| `cx_keyword`, `cx_photo_keyword` | keyword; photo–keyword pair | flat keywords |
| `cx_tag`, `cx_photo_tag` | tag in the tree; photo–tag–scheme triple | hierarchical tags from Lightroom, Media Pro, digiKam, Microsoft and ACDSee |
| `cx_person`, `cx_photo_person` | person; photo–person–source triple | people named in a photo |
| `cx_face_region` | region | face and other regions, as normalized rectangles |
| `cx_value_source` | photo × field | the tag each `cx_` value was taken from |
| `cx_value_conflict` | photo × field × losing tag | other values that disagreed with the winner |
| `cx_album`, `cx_album_photo` | album or folder; album–photo pair | the user's albums, nested in folders |
| `cx_smart_album` | smart album | a name and the query that finds its photos |
| `cx_import` | batch that added photos | "Last Import" and where photos came from |
| `cx_scan_history` | scan | what every scan found, even when it added nothing |

## 4. DDL (normative)

This is the complete version 1 schema. A new library is created by running it as
written, then sections 4.1 and 4.2.

```sql
-- cx unified photo library schema, version 1
-- Requires SQLite 3.37 or later (STRICT tables, generated columns).
-- Run on every open:  PRAGMA foreign_keys = ON;  PRAGMA journal_mode = WAL;

PRAGMA user_version = 1;

-- One row: facts about this library database.
CREATE TABLE cx_library (
    library_id        TEXT    NOT NULL PRIMARY KEY,        -- UUID, lowercase; same value as library_id in the library config
    schema_version    INTEGER NOT NULL,                    -- equals PRAGMA user_version
    created_at        TEXT    NOT NULL,                    -- UTC, ISO 8601 with Z
    created_by_app    TEXT    NOT NULL,                    -- the program's name, e.g. 'qfoto'
    created_by_version TEXT   NOT NULL,                    -- app version string
    migrated_from     TEXT                                 -- what the library was converted from; NULL for a new library
) STRICT;

-- One row per batch of photos added to the library (only when photos were added).
CREATE TABLE cx_import (
    import_id         INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    import_uuid       TEXT    NOT NULL UNIQUE,             -- UUID
    started_at        TEXT    NOT NULL,                    -- UTC
    finished_at       TEXT,                                -- UTC; NULL while running or if interrupted
    how               TEXT    NOT NULL CHECK (how IN ('import', 'scan', 'legacy')),
                                                           -- import: the app copied or moved files in
                                                           -- scan:   new files found in the library folder
                                                           -- legacy: carried over from an older library; how unknown
    photos_added      INTEGER NOT NULL DEFAULT 0 CHECK (photos_added >= 0),
    note              TEXT                                 -- free text, e.g. the source folder the user imported from
) STRICT;

-- One row per photo or video file in the library.
CREATE TABLE cx_photo (
    photo_id              INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,  -- stable; never reused; never derived from the path

    -- The file
    file_path             TEXT    NOT NULL UNIQUE,     -- relative to the library root, '/' separators, no leading '/', NFC
    file_name             TEXT    NOT NULL,            -- last component of file_path
    file_type             TEXT    NOT NULL,            -- lowercase extension without the dot: 'jpg', 'heic', 'dng', 'mov' ...
    media_kind            TEXT    NOT NULL CHECK (media_kind IN ('photo', 'video')),
    file_size_bytes       INTEGER NOT NULL CHECK (file_size_bytes >= 0),
    file_modified_at      TEXT    NOT NULL,            -- UTC, ISO 8601, up to 9 fractional digits, Z
    file_sha256           TEXT    CHECK (file_sha256 IS NULL OR length(file_sha256) = 64),
                                                       -- lowercase hex of the whole file; NULL only until first hashed
    converted_from        TEXT,                        -- set when the archived file is a conversion, e.g. 'heic'; NULL = original bytes

    -- Life cycle
    import_id             INTEGER REFERENCES cx_import (import_id) ON DELETE SET NULL,
    added_at              TEXT    NOT NULL,            -- UTC: when the row was created
    last_seen_at          TEXT    NOT NULL,            -- UTC: last scan that found the file
    missing_since         TEXT,                        -- UTC: first scan that did not find it; NULL = present
    trashed_at            TEXT,                        -- UTC: user moved it to the app's trash; NULL = not trashed

    -- Picture
    cx_width              INTEGER CHECK (cx_width  IS NULL OR cx_width  > 0),   -- as displayed (after orientation)
    cx_height             INTEGER CHECK (cx_height IS NULL OR cx_height > 0),   -- as displayed (after orientation)
    cx_orientation        INTEGER CHECK (cx_orientation IS NULL OR cx_orientation BETWEEN 1 AND 8),

    -- Date taken
    cx_date_taken         TEXT,      -- local wall-clock time, no zone, at the precision recorded:
                                     -- 'YYYY', 'YYYY-MM', 'YYYY-MM-DD', 'YYYY-MM-DDTHH:MM', 'YYYY-MM-DDTHH:MM:SS', 'YYYY-MM-DDTHH:MM:SS.fff'
    cx_date_taken_precision TEXT CHECK (cx_date_taken_precision IN ('year', 'month', 'day', 'minute', 'second', 'subsecond')),
    cx_date_taken_utc_offset TEXT CHECK (cx_date_taken_utc_offset IS NULL
                                     OR cx_date_taken_utc_offset GLOB '[+-][0-9][0-9]:[0-9][0-9]'),
    cx_date_taken_year    INTEGER GENERATED ALWAYS AS (CAST(substr(cx_date_taken, 1, 4) AS INTEGER)) VIRTUAL,
    cx_date_taken_month   INTEGER GENERATED ALWAYS AS (
                              CASE WHEN length(cx_date_taken) >= 7  THEN CAST(substr(cx_date_taken, 6, 2) AS INTEGER) END) VIRTUAL,
    cx_date_taken_day     INTEGER GENERATED ALWAYS AS (
                              CASE WHEN length(cx_date_taken) >= 10 THEN CAST(substr(cx_date_taken, 9, 2) AS INTEGER) END) VIRTUAL,
    cx_date_taken_utc     TEXT GENERATED ALWAYS AS (
                              CASE WHEN cx_date_taken_utc_offset IS NOT NULL
                                    AND cx_date_taken_precision IN ('minute', 'second', 'subsecond')
                                   THEN strftime('%Y-%m-%dT%H:%M:%fZ', cx_date_taken || cx_date_taken_utc_offset) END) VIRTUAL,

    -- Description
    cx_caption            TEXT,
    cx_headline           TEXT,
    cx_event              TEXT,
    cx_source             TEXT,

    -- Camera
    cx_camera_make        TEXT,
    cx_camera_model       TEXT,
    cx_camera_serial_number TEXT,
    cx_lens_model         TEXT,
    cx_software           TEXT,
    cx_aperture           REAL CHECK (cx_aperture IS NULL OR cx_aperture > 0),            -- f-number, e.g. 1.8
    cx_exposure_seconds   REAL CHECK (cx_exposure_seconds IS NULL OR cx_exposure_seconds > 0),  -- e.g. 0.008333 for 1/120
    cx_iso                INTEGER CHECK (cx_iso IS NULL OR cx_iso > 0),

    -- Place
    cx_sublocation        TEXT,      -- a named place inside the city, e.g. a park or building
    cx_city               TEXT,
    cx_state_province     TEXT,
    cx_country            TEXT,
    cx_country_code       TEXT,      -- ISO 3166 code as written, trimmed and upper-cased, e.g. 'US', 'USA'
    cx_latitude           REAL CHECK (cx_latitude  IS NULL OR cx_latitude  BETWEEN -90  AND 90),   -- decimal degrees, south negative
    cx_longitude          REAL CHECK (cx_longitude IS NULL OR cx_longitude BETWEEN -180 AND 180),  -- decimal degrees, west negative
    cx_altitude_meters    REAL,      -- negative below sea level
    cx_gps_map_datum      TEXT,      -- e.g. 'WGS-84'
    cx_gps_version        TEXT,      -- e.g. '2.3.0.0'

    CHECK ((cx_date_taken IS NULL) = (cx_date_taken_precision IS NULL)),
    CHECK ((cx_latitude IS NULL) = (cx_longitude IS NULL))
) STRICT;

CREATE INDEX cx_photo_by_sha256      ON cx_photo (file_sha256);
CREATE INDEX cx_photo_by_date_taken  ON cx_photo (cx_date_taken);
CREATE INDEX cx_photo_by_import      ON cx_photo (import_id);
CREATE INDEX cx_photo_missing        ON cx_photo (missing_since) WHERE missing_since IS NOT NULL;
CREATE INDEX cx_photo_trashed        ON cx_photo (trashed_at)    WHERE trashed_at    IS NOT NULL;

-- Processing state, one row per photo. Kept apart so cx_photo stays readable.
CREATE TABLE cx_photo_status (
    photo_id              INTEGER NOT NULL PRIMARY KEY REFERENCES cx_photo (photo_id) ON DELETE CASCADE,
    metadata_status       TEXT    NOT NULL DEFAULT 'pending' CHECK (metadata_status  IN ('pending', 'ok', 'error')),
    metadata_reader_version INTEGER,                   -- version of the metadata reader that produced the cx_ values
    metadata_read_at      TEXT,                        -- UTC
    metadata_error        TEXT,
    thumbnail_status      TEXT    NOT NULL DEFAULT 'pending' CHECK (thumbnail_status IN ('pending', 'ok', 'error')),
    thumbnail_spec_version INTEGER,                    -- thumbnail spec that produced the files (3 = Rules, section 7)
    thumbnail_made_at     TEXT,                        -- UTC
    thumbnail_error       TEXT,
    thumbnail_path_override TEXT                       -- only for names too long for the file system; else NULL
) STRICT;

-- XMP sidecar files merged into a photo's metadata.
CREATE TABLE cx_sidecar (
    sidecar_id            INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    photo_id              INTEGER NOT NULL REFERENCES cx_photo (photo_id) ON DELETE CASCADE,
    file_path             TEXT    NOT NULL UNIQUE,     -- same rules as cx_photo.file_path
    file_size_bytes       INTEGER NOT NULL CHECK (file_size_bytes >= 0),
    file_modified_at      TEXT    NOT NULL,
    file_sha256           TEXT    NOT NULL CHECK (length(file_sha256) = 64)
) STRICT;
CREATE INDEX cx_sidecar_by_photo ON cx_sidecar (photo_id);

-- Flat keywords (IPTC Keywords, dc:subject). One row per distinct keyword.
CREATE TABLE cx_keyword (
    keyword_id            INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    keyword               TEXT    NOT NULL UNIQUE      -- exactly as written, trimmed; 'Smith, John' is one keyword
) STRICT;

CREATE TABLE cx_photo_keyword (
    photo_id              INTEGER NOT NULL REFERENCES cx_photo   (photo_id)   ON DELETE CASCADE,
    keyword_id            INTEGER NOT NULL REFERENCES cx_keyword (keyword_id) ON DELETE CASCADE,
    PRIMARY KEY (photo_id, keyword_id)
) STRICT;
CREATE INDEX cx_photo_keyword_by_keyword ON cx_photo_keyword (keyword_id);

-- Hierarchical tags: one tree shared by every tagging scheme.
CREATE TABLE cx_tag (
    tag_id                INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    parent_tag_id         INTEGER REFERENCES cx_tag (tag_id) ON DELETE SET NULL,   -- NULL = top level
    tag_name              TEXT    NOT NULL,            -- one level, e.g. 'Paris'
    tag_path              TEXT    NOT NULL UNIQUE      -- every level joined with '|', e.g. 'Places|France|Paris'
) STRICT;
CREATE INDEX cx_tag_by_parent ON cx_tag (parent_tag_id);

CREATE TABLE cx_photo_tag (
    photo_id              INTEGER NOT NULL REFERENCES cx_photo (photo_id) ON DELETE CASCADE,
    tag_id                INTEGER NOT NULL REFERENCES cx_tag   (tag_id)   ON DELETE CASCADE,
    tag_scheme            TEXT    NOT NULL CHECK (tag_scheme IN
                              ('lightroom', 'media_pro', 'iptc_catalog_sets', 'digikam', 'microsoft', 'acdsee')),
    path_as_written       TEXT    NOT NULL,            -- the original string, with its original separator
    PRIMARY KEY (photo_id, tag_id, tag_scheme)
) STRICT;
CREATE INDEX cx_photo_tag_by_tag ON cx_photo_tag (tag_id);

-- People named in a photo.
CREATE TABLE cx_person (
    person_id             INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    person_name           TEXT    NOT NULL UNIQUE      -- exactly as written, trimmed
) STRICT;

CREATE TABLE cx_photo_person (
    photo_id              INTEGER NOT NULL REFERENCES cx_photo  (photo_id)  ON DELETE CASCADE,
    person_id             INTEGER NOT NULL REFERENCES cx_person (person_id) ON DELETE CASCADE,
    named_in              TEXT    NOT NULL CHECK (named_in IN ('iptc_person_in_image', 'media_pro_people', 'face_region')),
    PRIMARY KEY (photo_id, person_id, named_in)
) STRICT;
CREATE INDEX cx_photo_person_by_person ON cx_photo_person (person_id);

-- Face and other regions. Rectangles are normalized 0..1, top-left origin,
-- relative to the image as displayed (after orientation), like the source tags.
CREATE TABLE cx_face_region (
    region_id             INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    photo_id              INTEGER NOT NULL REFERENCES cx_photo  (photo_id)  ON DELETE CASCADE,
    person_id             INTEGER REFERENCES cx_person (person_id) ON DELETE SET NULL,
    region_type           TEXT    NOT NULL DEFAULT 'face' CHECK (region_type IN ('face', 'pet', 'focus', 'barcode', 'other')),
    name_as_written       TEXT,
    left_edge             REAL    NOT NULL CHECK (left_edge BETWEEN 0 AND 1),
    top_edge              REAL    NOT NULL CHECK (top_edge  BETWEEN 0 AND 1),
    width                 REAL    NOT NULL CHECK (width  BETWEEN 0 AND 1),
    height                REAL    NOT NULL CHECK (height BETWEEN 0 AND 1),
    image_width           INTEGER,                     -- AppliedToDimensions w; NULL if not written (Microsoft schema)
    image_height          INTEGER,                     -- AppliedToDimensions h
    region_scheme         TEXT    NOT NULL CHECK (region_scheme IN ('mwg', 'microsoft'))
) STRICT;
CREATE INDEX cx_face_region_by_photo  ON cx_face_region (photo_id);
CREATE INDEX cx_face_region_by_person ON cx_face_region (person_id);

-- Which source each cx_ value came from.
CREATE TABLE cx_value_source (
    photo_id              INTEGER NOT NULL REFERENCES cx_photo (photo_id) ON DELETE CASCADE,
    field                 TEXT    NOT NULL,            -- column name in cx_photo, e.g. 'cx_caption'
    source_tag            TEXT    NOT NULL,            -- exiftool group:tag, e.g. 'XMP-dc:Description', 'IPTC:Caption-Abstract'
    from_sidecar          INTEGER NOT NULL DEFAULT 0 CHECK (from_sidecar IN (0, 1)),
    PRIMARY KEY (photo_id, field)
) STRICT;

-- Values that lost to a higher-precedence source and differ from the winner.
CREATE TABLE cx_value_conflict (
    photo_id              INTEGER NOT NULL REFERENCES cx_photo (photo_id) ON DELETE CASCADE,
    field                 TEXT    NOT NULL,
    source_tag            TEXT    NOT NULL,
    from_sidecar          INTEGER NOT NULL DEFAULT 0 CHECK (from_sidecar IN (0, 1)),
    losing_value          TEXT    NOT NULL,            -- as text; numbers in their shortest exact decimal form
    PRIMARY KEY (photo_id, field, source_tag, from_sidecar)
) STRICT;

-- User albums and album folders.
CREATE TABLE cx_album (
    album_id              INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    parent_album_id       INTEGER REFERENCES cx_album (album_id) ON DELETE SET NULL,   -- folder that holds it; NULL = top level
    album_kind            TEXT    NOT NULL CHECK (album_kind IN ('album', 'folder')),  -- a folder holds albums, not photos
    album_name            TEXT    NOT NULL,
    sort_order            INTEGER NOT NULL DEFAULT 0,  -- position among its siblings
    created_at            TEXT    NOT NULL,            -- UTC
    description           TEXT
) STRICT;
CREATE INDEX cx_album_by_parent ON cx_album (parent_album_id);

CREATE TABLE cx_album_photo (
    album_id              INTEGER NOT NULL REFERENCES cx_album (album_id) ON DELETE CASCADE,
    photo_id              INTEGER NOT NULL REFERENCES cx_photo (photo_id) ON DELETE CASCADE,
    sort_order            INTEGER NOT NULL DEFAULT 0,
    added_at              TEXT    NOT NULL,            -- UTC
    PRIMARY KEY (album_id, photo_id)
) STRICT;
CREATE INDEX cx_album_photo_by_photo ON cx_album_photo (photo_id);

-- History of every scan, including those that added nothing.
CREATE TABLE cx_scan_history (
    scan_id               INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    started_at            TEXT    NOT NULL,
    finished_at           TEXT,
    import_id             INTEGER REFERENCES cx_import (import_id) ON DELETE SET NULL,  -- set when the scan added photos
    photos_added          INTEGER NOT NULL DEFAULT 0,
    photos_changed        INTEGER NOT NULL DEFAULT 0,
    photos_moved          INTEGER NOT NULL DEFAULT 0,
    photos_now_missing    INTEGER NOT NULL DEFAULT 0,
    photos_found_again    INTEGER NOT NULL DEFAULT 0,
    files_ignored         INTEGER NOT NULL DEFAULT 0,
    files_failed          INTEGER NOT NULL DEFAULT 0
) STRICT;

-- A read-only view for people browsing the database with any SQLite tool.
CREATE VIEW cx_photo_overview AS
SELECT
    p.photo_id,
    p.file_path,
    p.cx_date_taken,
    p.cx_caption,
    p.cx_city,
    p.cx_country,
    (SELECT group_concat(k.keyword, '; ')
       FROM cx_photo_keyword pk JOIN cx_keyword k USING (keyword_id)
      WHERE pk.photo_id = p.photo_id)                         AS keywords,
    (SELECT group_concat(DISTINCT pe.person_name)
       FROM cx_photo_person pp JOIN cx_person pe USING (person_id)
      WHERE pp.photo_id = p.photo_id)                         AS people,
    (SELECT group_concat(a.album_name, '; ')
       FROM cx_album_photo ap JOIN cx_album a USING (album_id)
      WHERE ap.photo_id = p.photo_id)                         AS albums,
    p.missing_since IS NOT NULL                               AS is_missing,
    p.trashed_at IS NOT NULL                                  AS is_trashed
FROM cx_photo p;
```

### 4.1 Version 2: the original fingerprint (2026-12-12)

Normative, like section 4. It is one forward-only migration, run after the section 4 DDL: a new library runs both, and an existing version 1 library runs only this. It adds each photo's original fingerprint (Rules, section 6): the SHA-256 of the photo's bytes as they first arrived. The value is never changed by edits, redates, moves or conversions.

```sql
-- cx unified photo library schema, version 2: the original fingerprint (Rules, section 6)

PRAGMA user_version = 2;

ALTER TABLE cx_photo ADD COLUMN original_sha256 TEXT
    CHECK (original_sha256 IS NULL OR length(original_sha256) = 64);
                                                   -- lowercase hex; NULL only until the file is first hashed

UPDATE cx_photo SET original_sha256 = file_sha256;

CREATE INDEX cx_photo_by_original_sha256 ON cx_photo (original_sha256);
```

### 4.2 Version 3: smart albums (2026-12-24)

Normative, and forward-only like section 4.1. It adds one table and changes no other.

```sql
-- photo library schema, version 3: smart albums (section 5.10)

PRAGMA user_version = 3;

CREATE TABLE cx_smart_album (
    smart_album_id        INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    parent_album_id       INTEGER REFERENCES cx_album (album_id) ON DELETE SET NULL,   -- folder that holds it; NULL = top level
    album_name            TEXT    NOT NULL,
    query                 TEXT    NOT NULL,            -- as typed, e.g. 'beach date:1990..1999'
    sort_order            INTEGER NOT NULL DEFAULT 0,  -- position among its siblings
    created_at            TEXT    NOT NULL,            -- UTC
    description           TEXT
) STRICT;
CREATE INDEX cx_smart_album_by_parent ON cx_smart_album (parent_album_id);
```

### 4.3 Version 4: the clip of a Live Photo (2026-12-29)

```sql
-- photo library schema, version 4: the clip of a Live Photo (section 5.13)

PRAGMA user_version = 4;

ALTER TABLE cx_photo ADD COLUMN live_photo_mark TEXT;  -- what a phone writes into a Live Photo and into its clip, the same in both; else NULL
ALTER TABLE cx_photo ADD COLUMN video_seconds REAL CHECK (video_seconds IS NULL OR video_seconds > 0);   -- how long a video lasts
ALTER TABLE cx_photo ADD COLUMN clip_of INTEGER REFERENCES cx_photo (photo_id) ON DELETE SET NULL;       -- the photo whose clip this video is
CREATE INDEX cx_photo_by_clip_of ON cx_photo (clip_of) WHERE clip_of IS NOT NULL;

ALTER TABLE cx_photo_status ADD COLUMN live_photo_read INTEGER NOT NULL DEFAULT 0 CHECK (live_photo_read IN (0, 1));
                                                   -- 1: the mark and the length have been looked for
```

## 5. Table and column reference

### 5.1 `cx_library`

One row, written when the library is created and never changed except
`schema_version` by a migration. `library_id` matches `library_id` in the
library config (section 9), which lets an app check that a database and a
config belong together. `migrated_from` records where a converted library came
from.

### 5.2 `cx_photo`

One row per photo or video file. It is the table a person reads first, so it
holds every value that has a single answer per photo.

**Identity and file.**

- `photo_id` is the identity. It never changes when the file is edited,
  renamed or moved, so album memberships and other links survive.
- `file_path` is the location. It is unique, but it is not the identity.
- `file_type` is the lowercase extension, used for display and filtering.
  The decoder sniffs the content and does not trust the extension.
- `media_kind` separates photos from videos.
- `file_size_bytes`, `file_modified_at` and `file_sha256` drive change
  detection. `file_sha256` is `NULL` only until the file is first
  hashed.
- `original_sha256` (version 2, section 4.1) is the photo's **original fingerprint**: the SHA-256 of its bytes as they first arrived. Edits, redates, moves and conversions never change it. It finds a re-imported photo, and a photo that came back under another path, even after it was edited (Rules, sections 3 and 6). It is indexed but not unique: photos that share a value are the library's duplicates.
  - **Setting it:** a new row takes the value of the XMP property `OriginalSHA256` (namespace `https://qroma.net/ns/original/1.0/`, prefix `qmorig`) in the file or its sidecar, else `file_sha256`. A row hashed for the first time takes its first hash. Updates in place and moves keep it.
  - **Reading it back:** when an index reads a file's metadata and finds the property, it becomes the row's `original_sha256` if the row has none or only the default, its own `file_sha256`. A row whose original differs from its file's hash already has a real one and keeps it. So a library rebuilt from its files recovers the originals of every photo an app changed.
  - **In the file:** the first time an app changes a file (a metadata or date write, or a HEIC kept as JPEG), the same write adds that XMP property, unless the file already has one. The value is the stored original, else the file's hash just before the write; a conversion writes the source's hash. An untouched file carries nothing: its bytes are its original.
  - **Naming:** the `[mmm]` of a photo with no recorded sub-seconds comes from this value (Rules, section 2).
- `converted_from` is set when the archived file is a conversion made at
  import, for example a HEIC saved as JPEG. `NULL` means the archived
  bytes are the original bytes. The JPEG says so itself, in the history XMP
  has for this (`xmpMM:History`: action `converted`, parameters `from heic to
  jpg`, software agent `qfoto`), so a rebuilt database has it too.

**Life cycle.**

- `import_id` points at the batch that added the photo. Deleting an import
  record leaves its photos in place (`ON DELETE SET NULL`).
- `added_at` and `last_seen_at` are set by scans.
- `missing_since` is set by the first scan that does not find the file. The
  row, its albums and its thumbnails are kept until the user runs an explicit
  "remove missing photos" action. There is no automatic purge. A
  later scan that finds the file again clears `missing_since`.
- `trashed_at` is the app's own trash, a user action. It is independent of
  `missing_since`.

**Date taken.**

- `cx_date_taken` is the time the photographer's camera showed, with no zone,
  at the precision recorded. A scan dated only "1975" is stored as `1975`,
  not as `1975-01-01T00:00:00`.
- `cx_date_taken_precision` says how much of it is known: `year`, `month`,
  `day`, `minute`, `second` or `subsecond`. A fallback millisecond suffix in
  a file name is never stored as sub-second precision.
- `cx_date_taken_utc_offset` is the offset in force where the photo was taken,
  when a source records it; otherwise `NULL`.
- `cx_date_taken_year`, `_month` and `_day` are **generated** from
  `cx_date_taken`, so they can never disagree with it. Timelines group by
  them.
- `cx_date_taken_utc` is generated too: the UTC instant, when the offset is
  known and the precision is at least a minute. Otherwise `NULL`.
- A photo with `cx_date_taken IS NULL` is **Undated**.

**Single-valued metadata.** The other `cx_` columns are described in
section 6, with their sources.

### 5.3 `cx_photo_status`

Processing state, kept apart from `cx_photo` so the photo table stays easy to
read. One row per photo, created with it.

- `metadata_status` / `thumbnail_status`: `pending`, `ok` or `error`.
- `metadata_reader_version`: the version of the reader that filled the `cx_`
  values. When the reader learns new tags, its version goes up and every row
  with a lower version is re-read once.
- `thumbnail_spec_version`: 3 for the spec in the Rules, section 7. A newer spec
  regenerates thumbnails in the background.
- `*_error`: the reason for an `error` status, in plain words. A row in
  `error` is retried only when its file changes, not on every launch.
- `thumbnail_path_override`: almost always `NULL`. It is set only when the
  thumbnail's natural name would be too long for the file system.

### 5.4 `cx_sidecar`

One row per XMP sidecar merged into a photo (`IMG_1.xmp` or `IMG_1.JPG.xmp`).
A sidecar is never a photo row. Its size, modification time and hash
are kept so that editing the sidecar triggers a metadata re-read of its photo.
When both sidecar names exist for one photo, both are read; `<name>.<ext>.xmp`
wins over `<name>.xmp`. Whether a sidecar ranks above or below the embedded
metadata depends on whether the photo's type is writable (section 6,
refinement 1).

### 5.5 Keywords: `cx_keyword`, `cx_photo_keyword`

One row per distinct keyword, exactly as written after trimming, and one link
row per photo and keyword. A keyword is never split on commas or any other
character, so `Smith, John` stays one keyword. `Beach` and `beach` are
different keywords, because that is how they were written; an app may offer
to merge them, but never merges silently.

### 5.6 Hierarchical tags: `cx_tag`, `cx_photo_tag`

Several programs store keyword hierarchies, each in its own tag and with its
own separator. The schema keeps **one tree** for all of them:

- `cx_tag` holds one row per node. `parent_tag_id` links a node to its parent
  (`NULL` at the top). `tag_path` is the full path with levels joined by `|`,
  for example `Places|Portugal|Lisbon`. Creating `Places|Portugal|Lisbon`
  also creates `Places` and `Places|Portugal` if they do not exist.
- `cx_photo_tag` links a photo to the **deepest** node of each path, once per
  tagging scheme that names it. `tag_scheme` says which program's tag it came
  from, and `path_as_written` keeps the original string with its original
  separator. When Lightroom and digiKam give the same path, the photo has one
  link per scheme to the same node.

| `tag_scheme` | Source tag | Separator in the source |
|---|---|---|
| `lightroom` | `lr:hierarchicalSubject` | `\|` |
| `media_pro` | `mediapro:CatalogSets` (XMP) | `\|` |
| `iptc_catalog_sets` | IPTC-IIM 2:255 `CatalogSets`, read only when the XMP copy is absent | `\|` |
| `digikam` | `digiKam:TagsList` | `/` |
| `microsoft` | `MicrosoftPhoto:LastKeywordXMP` | `/` |
| `acdsee` | `acdsee:categories` (XML); only nodes with `Assigned="1"` | XML nesting |

A level name that contains the canonical separator `|` (rare) has it replaced
by `¦` (U+00A6) in `tag_name` and `tag_path`; `path_as_written` keeps the
original.

### 5.7 People: `cx_person`, `cx_photo_person`

One row per distinct name, exactly as written, and one link row per photo,
person and source (`named_in`): `iptc_person_in_image`, `media_pro_people`
or `face_region`. The same person can be written differently in different
tags, for example a short name in `PersonInImage` and a full name in a face
region. The schema stores each spelling as written and does not guess that
they are the same person; qfoto can be told so in its people file (section 8).

### 5.8 `cx_face_region`

One row per region. The rectangle is stored the same way whatever the source:

- `left_edge`, `top_edge`, `width`, `height`: fractions 0–1 of the image,
  measured from its **top-left** corner.
- The coordinates refer to the image **as displayed**, after EXIF orientation
  is applied, which is how the maintainer's programs write both source schemas
  (checked on portrait photos, 2026-12-25). They are drawn on the upright
  image as they are, and a conversion to an upright JPEG leaves them alone.
- `image_width` / `image_height`: the image size the region was drawn on
  (MWG `AppliedToDimensions`, in pixels). The Microsoft schema does not
  record it, so these are `NULL` for Microsoft regions.
- `region_scheme`: `mwg` (`mwg-rs:Regions`) or `microsoft`
  (`MP:RegionInfo`). MWG centre coordinates are converted to the top-left
  form: `left_edge = x − w/2`, `top_edge = y − h/2`, clamped to 0–1.
- `person_id` links to `cx_person` when the region names someone. The name
  is also kept in `name_as_written`.

### 5.9 `cx_value_source` and `cx_value_conflict`

Every `cx_` column in `cx_photo` that has a value has one `cx_value_source`
row naming the tag it came from, as exiftool's `group:tag` (for example
`XMP-dc:Description`, `IPTC:Caption-Abstract`, `EXIF:Make`), and whether it
came from a sidecar.

When another source holds a **different** value for the same field, that
value goes into `cx_value_conflict`. A user or a repair tool can then see,
for example, that IPTC and XMP disagree on the caption. Values equal to the
winner, after trimming, are not recorded.

### 5.10 Albums: `cx_smart_album`, `cx_album`, `cx_album_photo`

- `album_kind` is `album` (holds photos) or `folder` (holds albums and other
  folders). `parent_album_id` nests them. Deleting a folder moves what it
  held to the top level (`ON DELETE SET NULL`); it never deletes albums.
- `sort_order` orders siblings, and orders photos inside an album in
  `cx_album_photo`.
- Memberships use `photo_id`, so they survive edits, renames and moves.
- A `cx_smart_album` holds no photos. Its `query` finds them each time, in the form the Requirements
  describe under "The query". It may sit in the same folders as albums.

The built-in views (All Photos, Undated, Timeline, Last Import, Trash, Missing) are
**queries**, not rows:

| View | Query |
|---|---|
| All Photos | `missing_since IS NULL AND trashed_at IS NULL`, and not the clip of a photo that is there (5.13) |
| Undated | the above `AND cx_date_taken IS NULL` |
| Timeline | the above, grouped by `cx_date_taken_year` (then month, day) |
| Last Import | photos whose `import_id` is the newest `cx_import` row with `photos_added > 0` |
| Trash | `trashed_at IS NOT NULL` |
| Missing | `missing_since IS NOT NULL` |

### 5.11 `cx_import` and `cx_scan_history`

- `cx_import` gets a row only when at least one photo was added.
  `how` is `import` when the app copied or moved files in, `scan` when new
  files were found in the library folder, and `legacy` for imports carried over
  from an older library. `import_uuid` gives every batch a
  stable id that does not depend on the database.
- `cx_scan_history` gets a row for **every** scan, so removals, moves and
  failures are on record even when nothing was added. `import_id` links a
  scan to the import it created, if any.

### 5.12 `cx_photo_overview` (view)

A convenience for people browsing the file: one row per photo with the date,
caption, place, and its keywords, people and albums joined into text. It is
read-only. Apps do not depend on it.

### 5.13 The clip of a Live Photo

A clip is a row of `cx_photo` like any other file, of the kind `video`. What makes it a clip:

- `clip_of`: the photo it belongs to. While that photo is there (neither missing nor trashed), the clip is in
  no list and no count, and is seen with its photo. A clip whose photo is gone is a video again, and
  keeps its `clip_of` for when the photo comes back.
- `live_photo_mark`: what the phone wrote into both files (`Apple:ContentIdentifier` in the photo's maker
  notes, `Keys:ContentIdentifier` in the video). A video belongs to the first photo with its mark.
- `video_seconds`: how long a video lasts (`QuickTime:Duration`). The Rules, section 5, say what it is
  needed for.
- `cx_photo_status.live_photo_read` is 0 in rows from before version 4. The next import or scan looks
  for the mark and the length there: in the videos, and in the photos taken about when a short one was.

## 6. Where each value comes from

This section is the **mapping table**. qfoto reads it as data: it is shipped as
`cx_value_sources.json`, generated from this section.

**Precedence:** for each field, the sources are tried in the order
listed and the first non-empty value wins. XMP comes first, then IPTC-IIM,
then EXIF. The date taken is the exception: it
ranks EXIF, then IPTC-IIM, then XMP, because EXIF comes from the camera and
XMP dates are often added by people, for scans or photos with no
`DateTimeOriginal` (section 6.2). Two refinements apply everywhere:

1. **Sidecar first, only for types that cannot be written.** For a file
   type the app cannot write metadata into (a proprietary RAW, for example),
   XMP from a sidecar file wins over XMP embedded in the file, because
   sidecars are what editing tools write for such files. It never wins over
   the file's own EXIF or IPTC-IIM: a RAW whose EXIF has a date keeps that
   date, so qfoto never writes a date into such a file's sidecar. For a type the app
   **can** write, the embedded metadata wins and a sidecar is read as a
   lower-ranked source; its differing values go to `cx_value_conflict`. The
   list of writable types is data in `cx_value_sources.json`. qfoto never creates
   or writes a sidecar for a writable type.
2. **Stale XMP.** If the file has an IPTC-IIM digest (Photoshop IRB 0x0425)
   and it does **not** match the current IIM data, an older tool edited the
   IIM after the XMP was written. For that file, IIM values win over XMP
   values.

Losing values that differ go to `cx_value_conflict` (section 5.9).

Source names are exiftool's tag names, so they can be used directly with
`exiftool -j -G1 -struct -n`:

- XMP and IPTC-IIM tags carry their family-1 group: `XMP-dc:Description`,
  `IPTC:City`.
- EXIF tags carry the family-0 group `EXIF`: `EXIF:Make`, `EXIF:GPSLatitude`.
  exiftool accepts that name, and a `-G1` read reports the same tag under its
  family-1 group (`IFD0`, `ExifIFD` or `GPS`).
- A field of an XMP structure is named by exiftool's flattened tag name, for
  example `XMP-iptcExt:LocationCreatedCity`. A `-struct` read reports it
  inside the structure (`XMP-iptcExt:LocationCreated`, field `City`).
- The face-region sources (6.6) are the structures themselves:
  `XMP-mwg-rs:RegionInfo` and `XMP-MP:RegionInfoMP`.

### 6.1 Technical facts (read from the image, not reconciled)

| Column | How it is read |
|---|---|
| `cx_width`, `cx_height` | pixel size of the primary image from the decoder, swapped when `cx_orientation` is 5–8, so they are the **displayed** size |
| `cx_orientation` | `EXIF:Orientation` (IFD0), which is what decoders apply; `XMP-tiff:Orientation` only if EXIF has none |

### 6.2 Date taken

The winning value sets `cx_date_taken`, `cx_date_taken_precision` and
`cx_date_taken_utc_offset`. The order is EXIF, then IPTC-IIM, then XMP:
the camera's date wins whenever the file has one, and the XMP dates are used
for photos without one. When qfoto sets a date it writes it to all three,
so they agree. The year, month, day and UTC columns are
generated from them by the schema (section 4) and have no source of their own.

| Order | Source | Notes |
|---|---|---|
| 1 | `EXIF:DateTimeOriginal` + `EXIF:SubSecTimeOriginal` + `EXIF:OffsetTimeOriginal` | |
| 2 | `EXIF:CreateDate` (DateTimeDigitized) + `EXIF:SubSecTimeDigitized` + `EXIF:OffsetTimeDigitized` | |
| 3 | `IPTC:DateCreated` + `IPTC:TimeCreated` | date-only when `TimeCreated` is absent |
| 4 | `XMP-exif:DateTimeOriginal` | may carry fractional seconds and an offset |
| 5 | `XMP-photoshop:DateCreated` | may be year-only or year-month: sets the precision |
| 6 | `XMP-xmp:CreateDate` | |
| 7 | `XMP-acdsee:DateTime` | |
| 8 | videos: `QuickTime:CreationDate` (has a zone), then `QuickTime:CreateDate` read as UTC (`-api QuickTimeUTC`) and converted to local time only when the zone is known, and no date when it is in 1904 | Rules, section 4 |

- **Parsing** follows the Rules, section 4: strict, all ISO 8601 and EXIF forms,
  `0000:00:00 00:00:00` and blanks mean "no date".
- **Sub-seconds**: read as a decimal fraction (`"5"` → `.500`) from the
  winning source, or, when it has none, from the first lower-ranked source
  whose date equals the winning date to the second (with EXIF first, an
  XMP copy written by an editor can carry the fraction the camera did not).
  The stored fraction always has three digits: shorter fractions are padded
  with zeros and longer ones keep their first three (`.123456789` →
  `.123`), as the column's `.fff` format says.
- **Offset**: from the winning value if it carries one; otherwise from the
  first lower-ranked source whose date equals the winning date to the second
  and carries one. Its source row names the tag it came from
  (`EXIF:OffsetTimeOriginal`, `IPTC:TimeCreated`, or the XMP date). An IPTC
  offset of `+00:00` is ignored unless another source agrees, because
  cameras often write it as a default.

### 6.3 Description

| Column | Sources, in order |
|---|---|
| `cx_caption` | `XMP-dc:Description` (the `x-default` language) → `IPTC:Caption-Abstract` → `XMP-acdsee:Caption` → `EXIF:ImageDescription` → `EXIF:UserComment` |
| `cx_headline` | `XMP-photoshop:Headline` → `IPTC:Headline` |
| `cx_event` | `XMP-iptcExt:Event` (`x-default`) |
| `cx_source` | `XMP-photoshop:Source` → `IPTC:Source` |

`EXIF:UserComment` is decoded by its character-code prefix (ASCII, Unicode,
JIS); an empty or all-space comment counts as empty. Camera boilerplate
captions such as `OLYMPUS DIGITAL CAMERA` count as empty; the list lives in
`cx_value_sources.json`.

### 6.4 Camera

| Column | Sources, in order |
|---|---|
| `cx_camera_make` | `XMP-tiff:Make` → `EXIF:Make` |
| `cx_camera_model` | `XMP-tiff:Model` → `EXIF:Model` |
| `cx_camera_serial_number` | `XMP-exifEX:SerialNumber` → `XMP-aux:SerialNumber` → `EXIF:SerialNumber` (tag 0xA431). Maker-note serials are not read: many metadata libraries cannot read them, so programs sharing this schema would store different values. |
| `cx_lens_model` | `XMP-exifEX:LensModel` → `XMP-aux:Lens` → `EXIF:LensModel` |
| `cx_software` | `XMP-xmp:CreatorTool` → `XMP-tiff:Software` → `EXIF:Software` |
| `cx_aperture` | `XMP-exif:FNumber` → `EXIF:FNumber` |
| `cx_exposure_seconds` | `XMP-exif:ExposureTime` → `EXIF:ExposureTime` |
| `cx_iso` | `XMP-exifEX:PhotographicSensitivity` → `XMP-exif:ISO` (first value) → `EXIF:ISO` (first value) |

### 6.5 Place

| Column | Sources, in order |
|---|---|
| `cx_sublocation` | `XMP-iptcExt:LocationCreatedSublocation` → `XMP-iptcCore:Location` → `IPTC:Sub-location` |
| `cx_city` | `XMP-iptcExt:LocationCreatedCity` → `XMP-photoshop:City` → `IPTC:City` |
| `cx_state_province` | `XMP-iptcExt:LocationCreatedProvinceState` → `XMP-photoshop:State` → `IPTC:Province-State` |
| `cx_country` | `XMP-iptcExt:LocationCreatedCountryName` → `XMP-photoshop:Country` → `IPTC:Country-PrimaryLocationName` |
| `cx_country_code` | `XMP-iptcExt:LocationCreatedCountryCode` → `XMP-iptcCore:CountryCode` → `IPTC:Country-PrimaryLocationCode`; trimmed and upper-cased |
| `cx_latitude`, `cx_longitude` | `XMP-exif:GPSLatitude` / `GPSLongitude` → `EXIF:GPSLatitude` / `GPSLongitude` with their `Ref` tags; the pair always comes from one source |
| `cx_altitude_meters` | `XMP-exif:GPSAltitude` + `GPSAltitudeRef` → `EXIF:GPSAltitude` + `GPSAltitudeRef`; negative when the reference is 1 (below sea level) |
| `cx_gps_map_datum` | `XMP-exif:GPSMapDatum` → `EXIF:GPSMapDatum` |
| `cx_gps_version` | `XMP-exif:GPSVersionID` → `EXIF:GPSVersionID`; stored dotted, `2.3.0.0` |

`LocationCreated` (where the photo was taken) is preferred over the older
`photoshop:*` and `Iptc4xmpCore:Location` fields, whose meaning is looser.

XMP GPS values come in the XMP form `"38,43.338N"` (degrees, decimal minutes,
direction) or as a signed decimal; both are accepted. A latitude of exactly
`0,0` with a longitude of `0,0` is treated as "no position".

### 6.6 Values with many entries (related tables)

These are **combined**, not ranked: every source contributes, and duplicates
are removed after trimming.

| Table | Sources |
|---|---|
| `cx_keyword` | `XMP-dc:Subject` ∪ `IPTC:Keywords` |
| `cx_tag` | the six schemes in section 5.6 |
| `cx_person` | `XMP-iptcExt:PersonInImage` ∪ `XMP-mediapro:People` ∪ region names |
| `cx_face_region` | `XMP-mwg-rs:RegionInfo` (`RegionList`: `Area` x, y, w, h, unit `normalized`; `Type`; `Name`; `AppliedToDimensions` w, h, unit `pixel`). Only if a file has **no** MWG regions: `XMP-MP:RegionInfoMP` (`Regions`: `Rectangle` `"x, y, w, h"`, top-left; `PersonDisplayName`). |

When a file holds both region schemes and they disagree (a region in one
with no match within 0.01 in the other), the extra Microsoft regions are
recorded in `cx_value_conflict` with field `cx_face_region`.

Region units other than `normalized` (area) and `pixel` (applied-to
dimensions) are not defined by MWG for faces. Such a region is skipped, and
the photo's `metadata_error` names it.

## 7. The 67 required tags, traced

These 67 tags are the metadata a photo library must not lose, and every one has a home.
This table is the checklist for the 67-tag conformance test (section 10, check 13).

### 7.1 EXIF (12)

| Tag | Stored in |
|---|---|
| Make | `cx_photo.cx_camera_make` |
| Camera Model Name | `cx_photo.cx_camera_model` |
| Serial Number | `cx_photo.cx_camera_serial_number` |
| Lens Model | `cx_photo.cx_lens_model` |
| DateTimeOriginal | `cx_photo.cx_date_taken` (+ precision, offset) |
| GPSAltitude | `cx_photo.cx_altitude_meters` |
| GPSAltitudeRef | sign of `cx_altitude_meters` |
| GPSLatitude | `cx_photo.cx_latitude` |
| GPSLatitudeRef | sign of `cx_latitude` |
| GPSLongitude | `cx_photo.cx_longitude` |
| GPSLongitudeRef | sign of `cx_longitude` |
| Software | `cx_photo.cx_software` |

### 7.2 IPTC-IIM (12)

| Tag | Stored in |
|---|---|
| Caption-Abstract | `cx_caption` |
| CatalogSets | `cx_tag` / `cx_photo_tag` (`tag_scheme = 'iptc_catalog_sets'`, when the XMP copy is absent; otherwise in `cx_value_conflict` if it differs) |
| City | `cx_city` |
| Country-PrimaryLocationCode | `cx_country_code` |
| Country-PrimaryLocationName | `cx_country` |
| DateCreated | `cx_date_taken` |
| Headline | `cx_headline` |
| Keywords | `cx_keyword` / `cx_photo_keyword` |
| Province-State | `cx_state_province` |
| Source | `cx_source` |
| Sub-location | `cx_sublocation` |
| TimeCreated | `cx_date_taken` and `cx_date_taken_utc_offset` |

### 7.3 XMP (43)

| Tag | Schema | Stored in |
|---|---|---|
| City | `photoshop:City` | `cx_city` |
| Country | `photoshop:Country` | `cx_country` |
| State | `photoshop:State` | `cx_state_province` |
| Location | `Iptc4xmpCore:Location` | `cx_sublocation` |
| LocationCreatedCity | `Iptc4xmpExt:LocationCreated/City` | `cx_city` |
| LocationCreatedCountryName | `…/CountryName` | `cx_country` |
| LocationCreatedProvinceState | `…/ProvinceState` | `cx_state_province` |
| LocationCreatedSublocation | `…/Sublocation` | `cx_sublocation` |
| LocationCreatedCountryCode | `…/CountryCode` | `cx_country_code` |
| CountryCode | `Iptc4xmpCore:CountryCode` | `cx_country_code` |
| Subject | `dc:subject` | `cx_keyword` |
| DateTimeOriginal | `exif:DateTimeOriginal` | `cx_date_taken` |
| CreateDate | `xmp:CreateDate` | `cx_date_taken` |
| DateCreated | `photoshop:DateCreated` | `cx_date_taken` |
| DateTime | `acdsee:datetime` | `cx_date_taken` |
| GPSLatitude | `exif:GPSLatitude` | `cx_latitude` |
| GPSLongitude | `exif:GPSLongitude` | `cx_longitude` |
| GPSAltitude | `exif:GPSAltitude` | `cx_altitude_meters` |
| GPSAltitudeRef | `exif:GPSAltitudeRef` | sign of `cx_altitude_meters` |
| GPSMapDatum | `exif:GPSMapDatum` | `cx_gps_map_datum` |
| GPSVersionID | `exif:GPSVersionID` | `cx_gps_version` |
| Caption | `acdsee:caption` (and `dc:description`) | `cx_caption` |
| Headline | `photoshop:Headline` | `cx_headline` |
| CreatorTool | `xmp:CreatorTool` | `cx_software` |
| People | `mediapro:People` | `cx_person` (`named_in = 'media_pro_people'`) |
| PersonInImage | `Iptc4xmpExt:PersonInImage` | `cx_person` (`named_in = 'iptc_person_in_image'`) |
| HierarchicalSubject | `lr:hierarchicalSubject` | `cx_tag` (`lightroom`) |
| CatalogSets | `mediapro:CatalogSets` | `cx_tag` (`media_pro`) |
| Categories | `acdsee:categories` | `cx_tag` (`acdsee`) |
| TagsList | `digiKam:TagsList` | `cx_tag` (`digikam`) |
| LastKeywordXMP | `MicrosoftPhoto:LastKeywordXMP` | `cx_tag` (`microsoft`) |
| RegionAppliedToDimensionsW | `mwg-rs:Regions/AppliedToDimensions/w` | `cx_face_region.image_width` |
| RegionAppliedToDimensionsH | `…/h` | `cx_face_region.image_height` |
| RegionAppliedToDimensionsUnit | `…/unit` | checked: must be `pixel` (section 6.6) |
| RegionName | `mwg-rs:RegionList/Name` | `cx_face_region.name_as_written`, `person_id` |
| RegionType | `mwg-rs:RegionList/Type` | `cx_face_region.region_type` |
| RegionAreaX | `…/Area/x` | `cx_face_region.left_edge` (converted from centre) |
| RegionAreaY | `…/Area/y` | `cx_face_region.top_edge` (converted from centre) |
| RegionAreaW | `…/Area/w` | `cx_face_region.width` |
| RegionAreaH | `…/Area/h` | `cx_face_region.height` |
| RegionAreaUnit | `…/Area/unit` | checked: must be `normalized` (section 6.6) |
| RegionPersonDisplayName | `MP:RegionInfo/Regions/PersonDisplayName` | `cx_face_region.name_as_written` (`microsoft`) |
| RegionRectangle | `MP:RegionInfo/Regions/Rectangle` | `cx_face_region` edges (`microsoft`) |

Two rows are checks rather than stored values: the region units. MWG
defines one unit for each, so storing them would add a column that never
varies. A file with another unit is reported, not silently stored.

## 8. Files next to the database

qfoto keeps its library folder, **`.qfoto/`**, inside the Master Folder.

| | Where |
|---|---|
| Database | `.qfoto/data/qfoto.db` |
| Original fingerprints that the files cannot say themselves, for a rebuild | `.qfoto/data/originals.json` |
| Clips of Live Photos that the files cannot say themselves, for a rebuild | `.qfoto/data/clips.json` |
| Original fingerprints of videos that went to another program | `.qfoto/data/given.json` |
| Config | `.qfoto/library.yaml` (section 9) |
| Thumbnails | `.qfoto/thumbs/large/…`, `.qfoto/thumbs/small/…` |
| Face pictures, in the folders of the nested tag that names the person | `.qfoto/faces/People/Family/Ana Silva/…` |
| Smart albums and albums, as readable text | `.qfoto/albums.yaml` |
| Which names are one person (optional) | `.qfoto/people.yaml` |
| The gallery's data and scripts | `.qfoto/gallery/…` |
| Street maps | `.qfoto/map-cache/…` |
| Logs | `.qfoto/logs/…` |
| A note for whoever finds the folder: what it is, and how to read it without qfoto | `.qfoto/README.txt` |

A thumbnail's path is the photo's `file_path` with `.jpg` appended to the **full** file name:
`2023/7 - July/IMG_1.HEIC` → `thumbs/large/2023/7 - July/IMG_1.HEIC.jpg`. Paths are not stored in the
database, except `cx_photo_status.thumbnail_path_override` for names too long for the file system.
The Rules, section 7, describe the thumbnails themselves.

While qfoto works, SQLite may keep `qfoto.db-wal` and `qfoto.db-shm` beside the database. When it is
done, qfoto folds them back in and leaves one ordinary file, which any SQLite program can open, also
from a read-only disk.

## 9. The library config

Plain YAML, UTF-8. Every key is written, defaults included, so a person can read the file without
qfoto. A loader must round-trip **every** key.

```yaml
config_version: 3
library_id: 6f1d2c1e-…            # same as cx_library.library_id
app: qfoto                        # the program that owns this library
photo_folder: "."                 # relative to the Master Folder; "." = the Master Folder itself
video_folder: "."                 # same rules; may differ from photo_folder
naming: date                      # date | original
tree_style: extended              # extended ("7 - July") | simple ("July")
month_language: en                # BCP 47 language code for month-folder names
photo_types: [jpg, jpeg, png, webp, gif]   # taken in as they are
convert_types: [heic, heif, tif, tiff, dng, cr2, cr3, nef, arw]   # taken in as a JPEG; the original stays
video_types: [mov, mp4, avi]
videos: true                      # false: videos are left where they are, but for the clips of Live Photos
handling: copy                    # copy | move
duplicates: skip                  # skip | keep
time_zone_policy: local_wall_clock   # the only value so far
time_zone: America/New_York       # for videos dated only in UTC; the computer's zone when the library is made
file_undated: true                # a scan files undated photos that gained a date; false for a folder qfoto did not make
street_maps: true                 # download street maps of where photos were taken
overrides:                        # optional, per media type
  video:
    naming: original
    handling: copy
```

## 10. Conformance checks

These run in qfoto's test suite.

**Schema:**

1. The section 4 DDL loads on SQLite 3.37 or later with `PRAGMA user_version` 1. After section 4.1 it
   is 2, and every existing row has `original_sha256 = file_sha256`. After section 4.2 it is 3, and after section 4.3 it is 4.
2. Every table name starts with `cx_`.
3. Every table is `STRICT`.
4. Every foreign key with `ON DELETE SET NULL` is on a nullable column, and every `NOT NULL` foreign
   key uses `CASCADE` or `RESTRICT`.
5. Every `cx_` column in `cx_photo` appears in section 6 and in `cx_value_sources.json`.

**Behaviour:**

6. `cx_date_taken = '2023-07-04T18:30:05.120'` with offset `+02:00` gives
   `cx_date_taken_utc = '2023-07-04T16:30:05.120Z'` and year, month and day 2023, 7 and 4.
7. `cx_date_taken = '1975'` with precision `year` gives year 1975, month and day `NULL`, and no UTC
   value.
8. `'2024-12-31T23:30:00'` at `-08:00` gives year 2024 (local) and UTC `2025-01-01T07:30:00.000Z`.
9. Deleting a `cx_import` row leaves its photos, with `import_id` `NULL`.
10. Changing a photo's `file_path` keeps its album memberships.
11. The keyword `Smith, John` is stored and read back as one keyword.
12. An offset of `2:00`, a latitude without a longitude, and a `media_kind` of `audio` are each
    rejected.

**The 67 tags:**

13. A synthetic photo with all 67 tags, a variant with only XMP, and a variant with a sidecar each
    index to the expected rows. The expected result is a canonical dump: tables in name order, rows
    ordered by their natural key (`file_path`, `keyword`, `tag_path`, `person_name`), ids replaced by
    those keys, and `cx_library` and app-recorded times left out. Any program that implements the
    schema can be compared with the same dump.

**The original fingerprint:**

14. A photo whose file is rewritten in place (new `file_sha256`) keeps its `original_sha256`. A file
    whose XMP has `qmorig:OriginalSHA256` is indexed with that value; a file without one gets its own
    `file_sha256`.

## 11. Settled questions

Settled with the Requirements on 2026-12-24:

- **Smart albums** are a table (section 4.2): a name, and the query as text.
- **People** are stored as each name is written. The people file, or Caixa, says which are one person.
- **Camera fields** (section 6.4) follow the general order, XMP first. It matters only when a program
  rewrote the camera's data in XMP, which is rare.
