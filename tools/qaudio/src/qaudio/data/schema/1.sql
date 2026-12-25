-- qaudio's database of a vault, version 1
-- Requires SQLite 3.37 or later (STRICT tables, generated columns).
-- Run on every open:  PRAGMA foreign_keys = ON;  PRAGMA journal_mode = WAL;

PRAGMA user_version = 1;

-- One row: facts about this vault.
CREATE TABLE cx_vault (
    vault_id          TEXT    NOT NULL PRIMARY KEY,        -- UUID, lowercase; the same as vault_id in vault.yaml
    schema_version    INTEGER NOT NULL,                    -- equals PRAGMA user_version
    created_at        TEXT    NOT NULL,                    -- UTC, ISO 8601 with Z
    created_by_app    TEXT    NOT NULL,                    -- the program's name: 'qaudio'
    created_by_version TEXT   NOT NULL,
    purpose           TEXT    NOT NULL,                    -- 'music', 'spoken', or another purpose's name
    names_said        TEXT    NOT NULL DEFAULT ''          -- what names.yaml said when it was last followed, as JSON
) STRICT;

-- One row for each time recordings came in.
CREATE TABLE cx_import (
    import_id         INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    import_uuid       TEXT    NOT NULL UNIQUE,
    started_at        TEXT    NOT NULL,                    -- UTC
    finished_at       TEXT,                                -- UTC; NULL while it runs, or when it was stopped
    how               TEXT    NOT NULL CHECK (how IN ('copy', 'move', 'in place', 'scan')),
    source            TEXT,                                -- the folder it came from, as given; NULL for a scan
    recordings_added  INTEGER NOT NULL DEFAULT 0 CHECK (recordings_added >= 0)
) STRICT;

-- Everyone and everything with a name: artists, composers, players, hosts, shows, stations.
CREATE TABLE cx_name (
    name_id           INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    name              TEXT    NOT NULL,                    -- as shown: the spelling used most, or the owner's choice
    name_key          TEXT    NOT NULL UNIQUE,             -- how names are compared (Rules, section 6)
    sort_name         TEXT    NOT NULL,                    -- its place in lists: 'Paper Lanterns, The'
    musicbrainz_id    TEXT,                                -- UUID, lowercase
    link              TEXT                                 -- pages elsewhere about them, a line for each (names.yaml)
) STRICT;
CREATE INDEX cx_name_by_musicbrainz ON cx_name (musicbrainz_id) WHERE musicbrainz_id IS NOT NULL;

-- Every way a name is written in the tags, or in names.yaml.
CREATE TABLE cx_spelling (
    spelling          TEXT    NOT NULL PRIMARY KEY,        -- exactly as written, trimmed
    name_id           INTEGER NOT NULL REFERENCES cx_name (name_id) ON DELETE CASCADE,
    uses              INTEGER NOT NULL DEFAULT 0 CHECK (uses >= 0)   -- credits written so
) STRICT;
CREATE INDEX cx_spelling_by_name ON cx_spelling (name_id);

-- Albums.
CREATE TABLE cx_release (
    release_id        INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    cx_album          TEXT    NOT NULL,                    -- as shown
    album_key         TEXT    NOT NULL,                    -- how albums are compared
    name_id           INTEGER REFERENCES cx_name (name_id) ON DELETE SET NULL,   -- whose it is; NULL: of many artists, or not known
    of_many_artists   INTEGER NOT NULL DEFAULT 0 CHECK (of_many_artists IN (0, 1)),
    release_key       TEXT    NOT NULL UNIQUE,             -- what makes it one album (Rules, section 7)
    cx_year           INTEGER CHECK (cx_year IS NULL OR cx_year BETWEEN 1000 AND 9999),   -- when it first came out, else when this one did
    cx_label          TEXT,
    cx_release_type   TEXT,                                -- 'album', 'single', 'live', 'compilation' ..., as the tags say
    discs             INTEGER NOT NULL DEFAULT 1 CHECK (discs >= 1),
    folder            TEXT,                                -- the folder its songs share, relative to the vault; NULL: none
    cover             TEXT,                                -- a picture in .qaudio/covers, by the start of its SHA-256
    loudness_measured_at TEXT,                             -- UTC; NULL: not yet, or not with the songs it has now
    loudness_lufs     REAL,                                -- of the whole album; NULL also for silence
    musicbrainz_release_id       TEXT,
    musicbrainz_release_group_id TEXT
) STRICT;
CREATE INDEX cx_release_by_name ON cx_release (name_id);

-- One row for each audio file.
CREATE TABLE cx_recording (
    recording_id      INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,   -- never used again, never worked out from the path

    -- The file
    file_path         TEXT    NOT NULL UNIQUE,             -- relative to the vault, '/' between folders, no '/' in front, NFC
    file_name         TEXT    NOT NULL,                    -- the last part of file_path
    file_type         TEXT    NOT NULL,                    -- the ending without its dot, in small letters: 'mp3'
    file_size_bytes   INTEGER NOT NULL CHECK (file_size_bytes >= 0),
    file_modified_at  TEXT    NOT NULL,                    -- UTC, up to 9 digits of a second, Z
    file_sha256       TEXT    NOT NULL CHECK (length(file_sha256) = 64),     -- of the whole file
    sound_sha256      TEXT    NOT NULL CHECK (length(sound_sha256) = 64),    -- of the sound alone (Rules, section 3): what the recording is known by
    sound_bytes       INTEGER NOT NULL CHECK (sound_bytes >= 0),   -- how many bytes that sound is: files that differ in it differ
    source_sound_sha256 TEXT  CHECK (source_sound_sha256 IS NULL OR length(source_sound_sha256) = 64),   -- the same of the file it was converted from
    converted_from    TEXT,                                -- the kind of sound it was, such as 'alac'; NULL: as it came
    plays_as_it_is    INTEGER NOT NULL CHECK (plays_as_it_is IN (0, 1)),   -- in every browser
    playable_path     TEXT,                                -- a copy browsers can play, for a file that is used where it lies

    -- Its life in the vault
    import_id         INTEGER REFERENCES cx_import (import_id) ON DELETE SET NULL,
    added_at          TEXT    NOT NULL,                    -- UTC
    last_seen_at      TEXT    NOT NULL,                    -- UTC: the last scan that found the file
    missing_since     TEXT,                                -- UTC: the first scan that did not; NULL: it is there
    reader_version    INTEGER NOT NULL,                    -- which version of qaudio's reader read the tags
    read_error        TEXT,                                -- why the tags could not be read

    -- The sound
    sound_kind        TEXT    NOT NULL,                    -- what is inside: 'mp3', 'aac', 'flac', 'alac' ...
    length_seconds    REAL    NOT NULL CHECK (length_seconds >= 0),
    bit_rate          INTEGER,                             -- bits a second
    sample_rate       INTEGER,                             -- samples a second
    bit_depth         INTEGER,
    channels          INTEGER,
    loudness_measured_at TEXT,                             -- UTC; NULL: not yet
    loudness_lufs     REAL,                                -- EBU R 128, integrated; NULL also for silence
    loudest_peak_dbfs REAL,                                -- its loudest sample

    -- What it is
    cx_title          TEXT,
    cx_subtitle       TEXT,
    release_id        INTEGER REFERENCES cx_release (release_id) ON DELETE SET NULL,
    show_id           INTEGER REFERENCES cx_name (name_id) ON DELETE SET NULL,   -- the show it is an episode of
    cx_disc_number    INTEGER CHECK (cx_disc_number  IS NULL OR cx_disc_number  > 0),
    cx_disc_count     INTEGER CHECK (cx_disc_count   IS NULL OR cx_disc_count   > 0),
    cx_track_number   INTEGER CHECK (cx_track_number IS NULL OR cx_track_number > 0),
    cx_track_count    INTEGER CHECK (cx_track_count  IS NULL OR cx_track_count  > 0),
    cx_is_compilation INTEGER CHECK (cx_is_compilation IN (0, 1)),
    cx_grouping       TEXT,
    cx_comment        TEXT,
    cx_description    TEXT,                                -- longer than a comment: what an episode is about
    cx_language       TEXT,                                -- as written, such as 'eng'
    cx_isrc           TEXT,
    cx_bpm            REAL,
    cx_stars          REAL    CHECK (cx_stars IS NULL OR cx_stars BETWEEN 0 AND 5),   -- in the file; the owner's own are in cx_listening

    -- When: 'YYYY', 'YYYY-MM' or 'YYYY-MM-DD', as much as is known
    cx_date_released       TEXT CHECK (cx_date_released       GLOB '[0-9][0-9][0-9][0-9]*'),
    cx_date_first_released TEXT CHECK (cx_date_first_released GLOB '[0-9][0-9][0-9][0-9]*'),
    cx_date_recorded       TEXT CHECK (cx_date_recorded       GLOB '[0-9][0-9][0-9][0-9]*'),
    cx_date_broadcast      TEXT CHECK (cx_date_broadcast      GLOB '[0-9][0-9][0-9][0-9]*'),
    cx_date_purchased      TEXT CHECK (cx_date_purchased      GLOB '[0-9][0-9][0-9][0-9]*'),
    cx_date                TEXT CHECK (cx_date                GLOB '[0-9][0-9][0-9][0-9]*'),   -- the one it is shown and filed by (Rules, section 5)
    cx_year                INTEGER GENERATED ALWAYS AS (CAST(substr(cx_date, 1, 4) AS INTEGER)) VIRTUAL,

    cover_in_file     TEXT,                                -- the picture in the file, by the start of its SHA-256
    cover             TEXT,                                -- that, or the one beside it, as it is in .qaudio/covers; NULL: none
    cx_musicbrainz_recording_id TEXT,
    cx_musicbrainz_track_id     TEXT
) STRICT;

CREATE INDEX cx_recording_by_sound   ON cx_recording (sound_sha256);
CREATE INDEX cx_recording_by_source  ON cx_recording (source_sound_sha256) WHERE source_sound_sha256 IS NOT NULL;
CREATE INDEX cx_recording_by_release ON cx_recording (release_id, cx_disc_number, cx_track_number);
CREATE INDEX cx_recording_by_show    ON cx_recording (show_id, cx_date) WHERE show_id IS NOT NULL;
CREATE INDEX cx_recording_by_import  ON cx_recording (import_id);
CREATE INDEX cx_recording_missing    ON cx_recording (missing_since) WHERE missing_since IS NOT NULL;

-- Who did what on a recording.
CREATE TABLE cx_credit (
    recording_id      INTEGER NOT NULL REFERENCES cx_recording (recording_id) ON DELETE CASCADE,
    role              TEXT    NOT NULL CHECK (role IN
                          ('artist', 'guest', 'album_artist', 'composer', 'lyricist', 'arranger', 'conductor', 'performer',
                           'remixer', 'producer', 'engineer', 'host', 'cast', 'writer', 'director', 'show', 'station')),
    position          INTEGER NOT NULL,                    -- from 1, in the order of the tag
    name_id           INTEGER NOT NULL REFERENCES cx_name (name_id) ON DELETE CASCADE,
    spelling          TEXT    NOT NULL,                    -- as written here
    detail            TEXT,                                -- a performer's instrument, or the part someone plays
    PRIMARY KEY (recording_id, role, position)
) STRICT;
CREATE INDEX cx_credit_by_name ON cx_credit (name_id, role);

CREATE TABLE cx_genre (
    genre_id          INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    genre             TEXT    NOT NULL,                    -- as shown: the spelling used most
    genre_key         TEXT    NOT NULL UNIQUE              -- how genres are compared
) STRICT;

CREATE TABLE cx_recording_genre (
    recording_id      INTEGER NOT NULL REFERENCES cx_recording (recording_id) ON DELETE CASCADE,
    genre_id          INTEGER NOT NULL REFERENCES cx_genre (genre_id) ON DELETE CASCADE,
    PRIMARY KEY (recording_id, genre_id)
) STRICT;
CREATE INDEX cx_recording_genre_by_genre ON cx_recording_genre (genre_id);

CREATE TABLE cx_lyrics (
    recording_id      INTEGER NOT NULL PRIMARY KEY REFERENCES cx_recording (recording_id) ON DELETE CASCADE,
    lyrics            TEXT    NOT NULL                     -- lines; '[01:23.45]' in front of one says when it is sung
) STRICT;

-- Which tag each value came from.
CREATE TABLE cx_value_source (
    recording_id      INTEGER NOT NULL REFERENCES cx_recording (recording_id) ON DELETE CASCADE,
    field             TEXT    NOT NULL,                    -- a column of cx_recording, or a role of cx_credit
    source_tag        TEXT    NOT NULL,                    -- the tag's name, or 'file name', or 'folder'
    PRIMARY KEY (recording_id, field)
) STRICT;

-- Values that were not used because another tag was asked first, and that say something else.
CREATE TABLE cx_value_conflict (
    recording_id      INTEGER NOT NULL REFERENCES cx_recording (recording_id) ON DELETE CASCADE,
    field             TEXT    NOT NULL,
    source_tag        TEXT    NOT NULL,
    losing_value      TEXT    NOT NULL,
    PRIMARY KEY (recording_id, field, source_tag)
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
    recording_id      INTEGER REFERENCES cx_recording (recording_id) ON DELETE SET NULL,   -- NULL: not in the vault
    title             TEXT,                                -- as the file says; the same for those below
    creator           TEXT,
    album             TEXT,
    length_seconds    REAL,
    location          TEXT,
    identifier        TEXT,
    PRIMARY KEY (playlist_id, position)
) STRICT;
CREATE INDEX cx_playlist_entry_by_recording ON cx_playlist_entry (recording_id);

-- The lists of other programs (.m3u) that were seen, so that each becomes a playlist once at most.
CREATE TABLE cx_list (
    list_sha256       TEXT    NOT NULL PRIMARY KEY CHECK (length(list_sha256) = 64),   -- of the file
    file_path         TEXT    NOT NULL,                    -- where it was
    playlist_path     TEXT                                 -- relative to the vault; NULL: it only named the album it lay beside
) STRICT;

-- The covers that lie beside recordings, one for a folder.
CREATE TABLE cx_picture (
    folder            TEXT    NOT NULL PRIMARY KEY,        -- relative to the vault
    file_path         TEXT    NOT NULL,                    -- the picture: of several, the largest file
    file_size_bytes   INTEGER NOT NULL,
    file_modified_at  TEXT    NOT NULL,
    cover             TEXT                                 -- in .qaudio/covers; NULL: it cannot be read
) STRICT;

-- The about.md files.
CREATE TABLE cx_about (
    about_id          INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    kind              TEXT    NOT NULL CHECK (kind IN ('artist', 'album', 'show')),
    name_id           INTEGER REFERENCES cx_name (name_id) ON DELETE CASCADE,         -- for an artist or a show
    release_id        INTEGER REFERENCES cx_release (release_id) ON DELETE CASCADE,   -- for an album
    file_path         TEXT    NOT NULL UNIQUE,             -- relative to the vault
    file_sha256       TEXT    NOT NULL CHECK (length(file_sha256) = 64),
    fields            TEXT    NOT NULL,                    -- the facts at the top, as JSON
    body              TEXT    NOT NULL,                    -- the text, as Markdown
    notes             TEXT    NOT NULL,                    -- the owner's own words, as Markdown
    CHECK ((kind = 'album') = (name_id IS NULL)),
    CHECK ((kind = 'album') = (release_id IS NOT NULL))
) STRICT;
CREATE INDEX cx_about_by_name    ON cx_about (name_id);
CREATE INDEX cx_about_by_release ON cx_about (release_id);

-- Pictures of artists and shows: artist.jpg and show.jpg in their folder, or in .qaudio/about; there also covers of albums, in a
-- vault that is used where it lies.
CREATE TABLE cx_portrait (
    file_path         TEXT    NOT NULL PRIMARY KEY,        -- relative to the vault
    name_id           INTEGER UNIQUE REFERENCES cx_name (name_id) ON DELETE CASCADE,         -- whose it is
    release_id        INTEGER UNIQUE REFERENCES cx_release (release_id) ON DELETE CASCADE,   -- or of which album
    file_size_bytes   INTEGER NOT NULL,
    file_modified_at  TEXT    NOT NULL,
    picture           TEXT,                                -- in .qaudio/covers, by the start of its SHA-256; NULL: it cannot be read
    CHECK ((name_id IS NULL) <> (release_id IS NULL))
) STRICT;

-- What the owner did with a recording. Kept by its sound, so it outlives the file's name, its tags and this database
-- (listening.json has the same).
CREATE TABLE cx_listening (
    sound_sha256      TEXT    NOT NULL PRIMARY KEY CHECK (length(sound_sha256) = 64),
    added_at          TEXT,                                -- UTC: when another program had it first
    plays             INTEGER NOT NULL DEFAULT 0 CHECK (plays >= 0),   -- those another program counted
    last_played_at    TEXT,                                -- UTC
    stars             REAL    CHECK (stars IS NULL OR stars BETWEEN 0 AND 5),
    stars_given_at    TEXT,                                -- UTC: when they were given in qaudio; NULL: another program told them
    place_seconds     REAL    CHECK (place_seconds IS NULL OR place_seconds >= 0),   -- where to go on
    place_at          TEXT,                                -- UTC: when it was left there
    heard_at          TEXT                                 -- UTC: when an episode was heard to its end, or marked so
) STRICT;

-- Every play qaudio's service saw (plays/<year>.jsonl has the same).
CREATE TABLE cx_play (
    sound_sha256      TEXT    NOT NULL CHECK (length(sound_sha256) = 64),
    played_at         TEXT    NOT NULL,                    -- UTC
    PRIMARY KEY (sound_sha256, played_at)
) STRICT;

-- Every scan, also those that found nothing new.
CREATE TABLE cx_scan_history (
    scan_id           INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    started_at        TEXT    NOT NULL,
    finished_at       TEXT,
    import_id         INTEGER REFERENCES cx_import (import_id) ON DELETE SET NULL,   -- when it added recordings
    recordings_added  INTEGER NOT NULL DEFAULT 0,
    recordings_changed INTEGER NOT NULL DEFAULT 0,
    recordings_moved  INTEGER NOT NULL DEFAULT 0,
    recordings_missing INTEGER NOT NULL DEFAULT 0,
    recordings_found_again INTEGER NOT NULL DEFAULT 0,
    files_failed      INTEGER NOT NULL DEFAULT 0
) STRICT;

-- For people who look through the database with any SQLite program.
CREATE VIEW cx_recording_overview AS
SELECT
    r.recording_id,
    r.file_path,
    r.cx_title,
    (SELECT group_concat(c.spelling, '; ') FROM cx_credit c
      WHERE c.recording_id = r.recording_id AND c.role = 'artist')          AS artists,
    a.cx_album,
    r.cx_disc_number,
    r.cx_track_number,
    s.name                                                                  AS show,
    r.cx_date,
    (SELECT group_concat(g.genre, '; ') FROM cx_recording_genre rg JOIN cx_genre g USING (genre_id)
      WHERE rg.recording_id = r.recording_id)                               AS genres,
    r.length_seconds,
    coalesce(l.plays, 0)
        + (SELECT count(*) FROM cx_play p WHERE p.sound_sha256 = r.sound_sha256)           AS plays,
    l.stars,
    r.missing_since IS NOT NULL                                             AS is_missing
FROM cx_recording r
LEFT JOIN cx_release   a USING (release_id)
LEFT JOIN cx_name      s ON s.name_id = r.show_id
LEFT JOIN cx_listening l USING (sound_sha256);
