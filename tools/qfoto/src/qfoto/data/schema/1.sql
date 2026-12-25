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
