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
