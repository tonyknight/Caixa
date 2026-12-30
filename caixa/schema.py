"""The schema of `caixa.sqlite`, the master database, as ordered migrations.

The master sees every domain and links items to people. It is separate from each collector's own
database (Chattr's `chattr.sqlite` and so on): the only contract between them is the handoff, in
which a collector's adapter reads the collector's database and upserts here by stable id.

- `people`, `aliases`: who is who, and every name, number, address or username each is known by.
- `items`: one row per message, mail, call or voicemail, with the stable id the collector gave it,
  its time (UTC, the sender's offset, precision), text, the page that shows it, privacy, content
  hash and version.
- `item_people`: every person involved in an item, by role.
- `imports`: provenance of each run.
- `change_log`: append-only (triggers refuse edits and deletes); the change number only grows, so
  anything built on top (an index, a knowledge store) can ask "what changed since N".
- `accounts`, `mail`, `mail_accounts`, `mail_threads`: the mail imported through Caixa's mail
  workflow (Phase 1.5), each mail with its facts and account, each conversation with its summary.
- `documents` and around it (Phase 1.5 - PDF): every document filed in the box (one `items` row
  each, type `document`), where it was found (`document_sources`), the text of each page and its
  full-text index (`document_pages`, `documents_fts`), every fact with where it came from
  (`document_fields`), what was done to it (`document_runs`), its tags, its author (`authors`,
  `author_aliases`), and the passages semantic search reads (`chunks`).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

MIGRATION_1 = """
CREATE TABLE people (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    is_owner INTEGER NOT NULL DEFAULT 0 CHECK (is_owner IN (0, 1)),
    notes TEXT,
    created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX people_one_owner ON people (is_owner) WHERE is_owner = 1;

CREATE TABLE aliases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER NOT NULL REFERENCES people (id),
    kind TEXT NOT NULL CHECK (kind IN ('phone', 'email', 'username', 'name')),
    value TEXT NOT NULL,
    normalized TEXT NOT NULL,
    service TEXT,
    source TEXT NOT NULL DEFAULT 'human'
);
CREATE UNIQUE INDEX aliases_unique ON aliases (kind, normalized, COALESCE(service, ''));
CREATE INDEX aliases_by_person ON aliases (person_id);

CREATE TABLE imports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    collector TEXT NOT NULL,
    source TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    inserted INTEGER NOT NULL DEFAULT 0,
    updated INTEGER NOT NULL DEFAULT 0,
    unchanged INTEGER NOT NULL DEFAULT 0,
    linked INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'running',
    details TEXT
);

CREATE TABLE items (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    collector TEXT NOT NULL,
    service TEXT,
    conversation TEXT,
    timestamp_utc TEXT NOT NULL,
    tz_offset_minutes INTEGER,
    time_precision TEXT NOT NULL DEFAULT 'second',
    text TEXT,
    file_path TEXT,
    anchor TEXT,
    privacy TEXT NOT NULL DEFAULT 'private' CHECK (privacy IN ('private', 'family', 'public')),
    content_hash TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    first_import_id INTEGER REFERENCES imports (id),
    last_import_id INTEGER REFERENCES imports (id)
);
CREATE INDEX items_by_time ON items (timestamp_utc);
CREATE INDEX items_by_conversation ON items (collector, conversation);

CREATE TABLE item_people (
    item_id TEXT NOT NULL REFERENCES items (id),
    person_id INTEGER NOT NULL REFERENCES people (id),
    role TEXT NOT NULL CHECK (role IN ('sender', 'recipient', 'participant', 'depicted', 'mentioned')),
    PRIMARY KEY (item_id, person_id, role)
);
CREATE INDEX item_people_by_person ON item_people (person_id, role);

CREATE TABLE change_log (
    change INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id TEXT NOT NULL,
    operation TEXT NOT NULL CHECK (operation IN ('insert', 'update', 'link')),
    version INTEGER NOT NULL,
    import_id INTEGER REFERENCES imports (id),
    at TEXT NOT NULL
);
CREATE TRIGGER change_log_no_update BEFORE UPDATE ON change_log
BEGIN SELECT RAISE(ABORT, 'change_log is append-only'); END;
CREATE TRIGGER change_log_no_delete BEFORE DELETE ON change_log
BEGIN SELECT RAISE(ABORT, 'change_log is append-only'); END;
"""

# Version 2: the category a person is sorted into on the box's index page (NULL: not yet).
MIGRATION_2 = """
ALTER TABLE people ADD COLUMN category TEXT;
"""

# Version 3: items can be deleted (their owner took someone out of the box), and the change log
# says so. The log's CHECK names the operations, so the table is made again with the old rows.
MIGRATION_3 = """
CREATE TABLE change_log_3 (
    change INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id TEXT NOT NULL,
    operation TEXT NOT NULL CHECK (operation IN ('insert', 'update', 'link', 'delete')),
    version INTEGER NOT NULL,
    import_id INTEGER REFERENCES imports (id),
    at TEXT NOT NULL
);
INSERT INTO change_log_3 SELECT change, item_id, operation, version, import_id, at FROM change_log;
DROP TABLE change_log;
ALTER TABLE change_log_3 RENAME TO change_log;
CREATE TRIGGER change_log_no_update BEFORE UPDATE ON change_log
BEGIN SELECT RAISE(ABORT, 'change_log is append-only'); END;
CREATE TRIGGER change_log_no_delete BEFORE DELETE ON change_log
BEGIN SELECT RAISE(ABORT, 'change_log is append-only'); END;
"""

# Version 4: mail (Phase 1.5): the accounts mail comes from, the facts of every imported mail (its
# plain text is its item's `text`), the accounts a mail was seen in, and each conversation with what
# later steps add to it (the page that shows it, the person it is filed with, its summary).
MIGRATION_4 = """
CREATE TABLE accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE mail (
    item_id TEXT PRIMARY KEY REFERENCES items (id),
    account_id INTEGER NOT NULL REFERENCES accounts (id),
    message_id TEXT,
    thread_key TEXT NOT NULL,
    date_utc TEXT NOT NULL,
    tz_offset_minutes INTEGER,
    sender_address TEXT,
    sender_name TEXT,
    recipients TEXT NOT NULL DEFAULT '[]',
    subject TEXT NOT NULL DEFAULT ''
);
CREATE INDEX mail_by_thread ON mail (thread_key);
CREATE INDEX mail_by_sender ON mail (sender_address);
CREATE TABLE mail_accounts (
    item_id TEXT NOT NULL REFERENCES items (id),
    account_id INTEGER NOT NULL REFERENCES accounts (id),
    PRIMARY KEY (item_id, account_id)
);
CREATE TABLE mail_threads (
    thread_key TEXT PRIMARY KEY,
    account_id INTEGER REFERENCES accounts (id),
    subject TEXT NOT NULL DEFAULT '',
    first_utc TEXT,
    last_utc TEXT,
    mails INTEGER NOT NULL DEFAULT 0,
    files INTEGER NOT NULL DEFAULT 0,
    home_person_id INTEGER REFERENCES people (id),
    page TEXT,
    summary TEXT,
    summary_model TEXT,
    summary_at TEXT,
    summary_hash TEXT
);
"""

# Version 5: subcategories of the four categories people are sorted into (two levels at most), and
# the subcategory a person is in (NULL: the category itself).
MIGRATION_5 = """
CREATE TABLE subcategories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    parent_id INTEGER REFERENCES subcategories (id),
    name TEXT NOT NULL COLLATE NOCASE
);
CREATE UNIQUE INDEX subcategories_unique ON subcategories (category, COALESCE(parent_id, 0), name);
ALTER TABLE people ADD COLUMN subcategory_id INTEGER REFERENCES subcategories (id);
"""

# Version 6: documents (Phase 1.5 - PDF). A document is an `items` row (type `document`, id
# `<format>:<source sha256>`); its facts are in `documents`, each fact's sources and evidence in
# `document_fields`. Page text is indexed by `documents_fts` (external content, kept in step by
# triggers), accents ignored. `chunks` is keyed by item so other domains can add theirs later.
MIGRATION_6 = """
CREATE TABLE authors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    kind TEXT NOT NULL DEFAULT 'organization' CHECK (kind IN ('organization', 'person')),
    person_id INTEGER REFERENCES people (id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE author_aliases (
    author_id INTEGER NOT NULL REFERENCES authors (id) ON DELETE CASCADE,
    alias TEXT NOT NULL,
    normalized TEXT NOT NULL UNIQUE
);
CREATE INDEX author_aliases_by_author ON author_aliases (author_id);

CREATE TABLE documents (
    item_id TEXT PRIMARY KEY REFERENCES items (id),
    format TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    source_sha256 TEXT NOT NULL UNIQUE,
    archived_sha256 TEXT,
    size INTEGER NOT NULL,
    pages INTEGER,
    title TEXT,
    author_id INTEGER REFERENCES authors (id),
    category TEXT,
    type TEXT,
    date TEXT,
    date_precision TEXT CHECK (date_precision IN ('day', 'month', 'year')),
    date_kind TEXT,
    summary TEXT,
    summary_model TEXT,
    processing_status TEXT NOT NULL DEFAULT 'archived'
        CHECK (processing_status IN ('archived', 'needs_review', 'failed')),
    ocr_status TEXT NOT NULL DEFAULT 'not_needed'
        CHECK (ocr_status IN ('not_needed', 'done', 'partial', 'needs_ocr', 'failed')),
    validation_status TEXT NOT NULL DEFAULT 'passed'
        CHECK (validation_status IN ('passed', 'unchanged_copy', 'failed')),
    ai_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (ai_status IN ('pending', 'processing', 'completed', 'needs_review', 'failed')),
    review TEXT NOT NULL DEFAULT '[]',
    text_hash TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX documents_by_author ON documents (author_id);
CREATE INDEX documents_by_date ON documents (date);
CREATE INDEX documents_by_text ON documents (text_hash);

CREATE TABLE document_sources (
    item_id TEXT NOT NULL REFERENCES items (id),
    path TEXT NOT NULL,
    filename TEXT NOT NULL,
    size INTEGER,
    modified TEXT,
    first_seen TEXT NOT NULL,
    import_id INTEGER REFERENCES imports (id),
    PRIMARY KEY (item_id, path)
);

CREATE TABLE document_pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id TEXT NOT NULL REFERENCES items (id),
    page INTEGER NOT NULL,
    text TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'pdf' CHECK (source IN ('pdf', 'ocr')),
    class TEXT,
    quality TEXT,
    UNIQUE (item_id, page)
);
CREATE VIRTUAL TABLE documents_fts USING fts5(
    text, content = 'document_pages', content_rowid = 'id',
    tokenize = 'unicode61 remove_diacritics 2'
);
CREATE TRIGGER document_pages_indexed AFTER INSERT ON document_pages BEGIN
    INSERT INTO documents_fts (rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER document_pages_unindexed AFTER DELETE ON document_pages BEGIN
    INSERT INTO documents_fts (documents_fts, rowid, text) VALUES ('delete', old.id, old.text);
END;
CREATE TRIGGER document_pages_reindexed AFTER UPDATE OF text ON document_pages BEGIN
    INSERT INTO documents_fts (documents_fts, rowid, text) VALUES ('delete', old.id, old.text);
    INSERT INTO documents_fts (rowid, text) VALUES (new.id, new.text);
END;

CREATE TABLE document_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id TEXT NOT NULL REFERENCES items (id),
    stage TEXT NOT NULL
        CHECK (stage IN ('import', 'inspect', 'ocr', 'validate', 'enrich', 'reprocess', 'correct')),
    tool TEXT,
    version TEXT,
    settings TEXT,
    model TEXT,
    provider TEXT,
    prompt_version TEXT,
    schema_version TEXT,
    result TEXT NOT NULL,
    report TEXT,
    at TEXT NOT NULL
);
CREATE INDEX document_runs_by_item ON document_runs (item_id);

CREATE TABLE document_fields (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id TEXT NOT NULL REFERENCES items (id),
    field TEXT NOT NULL,
    value TEXT,
    number REAL,
    source TEXT NOT NULL CHECK (source IN (
        'original_filename', 'pdf_metadata', 'pdf_content', 'ocr', 'ai_inference', 'user_verified'
    )),
    evidence TEXT,
    page INTEGER,
    state TEXT NOT NULL DEFAULT 'proposed'
        CHECK (state IN ('proposed', 'applied', 'conflict', 'rejected')),
    run_id INTEGER REFERENCES document_runs (id) ON DELETE SET NULL
);
CREATE INDEX document_fields_by_item ON document_fields (item_id, field);

CREATE TABLE tags (
    name TEXT PRIMARY KEY COLLATE NOCASE,
    starter INTEGER NOT NULL DEFAULT 0 CHECK (starter IN (0, 1))
);
INSERT INTO tags (name, starter) VALUES
    ('banking', 1), ('statement', 1), ('bill', 1), ('utilities', 1), ('receipt', 1),
    ('invoice', 1), ('cheque', 1), ('tax', 1), ('insurance', 1), ('medical', 1), ('legal', 1),
    ('property', 1), ('correspondence', 1), ('pension', 1), ('car', 1), ('home', 1);
CREATE TABLE document_tags (
    item_id TEXT NOT NULL REFERENCES items (id),
    tag TEXT NOT NULL COLLATE NOCASE,
    source TEXT NOT NULL DEFAULT 'ai_inference' CHECK (source IN ('ai_inference', 'user_verified')),
    PRIMARY KEY (item_id, tag)
);

CREATE TABLE chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id TEXT NOT NULL REFERENCES items (id),
    page INTEGER,
    start INTEGER,
    end INTEGER,
    text TEXT NOT NULL,
    embedding BLOB,
    embedding_model TEXT
);
CREATE INDEX chunks_by_item ON chunks (item_id);
"""

# Version 7: whether a fact's evidence was found where it was said to be (NULL: nothing to check).
MIGRATION_7 = """
ALTER TABLE document_fields ADD COLUMN verified INTEGER CHECK (verified IN (0, 1));
"""

# Version 8: identities (InterfaceUpdates). Every person of the box is an identity with a kind:
# a person, a business or an organization. An item's links gain `author` (who wrote a document;
# a document's `sender` link becomes its `author`) and `named` (a name in a file name or a tag);
# SQLite cannot change a CHECK, so `item_people` is made again. `found_names` holds every name an
# import found that could be an identity, until it is matched to one, made into one, or kept as a
# tag; `found_name_items` says which items each came from, so one decision links them all.
MIGRATION_8 = """
ALTER TABLE people ADD COLUMN kind TEXT NOT NULL DEFAULT 'person'
    CHECK (kind IN ('person', 'business', 'organization'));

CREATE TABLE item_people_8 (
    item_id TEXT NOT NULL REFERENCES items (id),
    person_id INTEGER NOT NULL REFERENCES people (id),
    role TEXT NOT NULL CHECK (role IN ('sender', 'recipient', 'participant', 'depicted',
        'mentioned', 'author', 'named')),
    PRIMARY KEY (item_id, person_id, role)
);
INSERT OR IGNORE INTO item_people_8 (item_id, person_id, role)
    SELECT item_id, person_id,
        CASE WHEN role = 'sender' AND item_id IN (SELECT item_id FROM documents) THEN 'author'
        ELSE role END
    FROM item_people;
DROP TABLE item_people;
ALTER TABLE item_people_8 RENAME TO item_people;
CREATE INDEX item_people_by_person ON item_people (person_id, role);

CREATE TABLE found_names (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    normalized TEXT NOT NULL,
    source TEXT NOT NULL
        CHECK (source IN ('author', 'filename_tag', 'photo_tag', 'video_tag', 'handle')),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'matched', 'tag')),
    person_id INTEGER REFERENCES people (id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    UNIQUE (source, normalized)
);
CREATE INDEX found_names_by_status ON found_names (status, source);

CREATE TABLE found_name_items (
    found_name_id INTEGER NOT NULL REFERENCES found_names (id) ON DELETE CASCADE,
    item_id TEXT NOT NULL REFERENCES items (id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    PRIMARY KEY (found_name_id, item_id, role)
);
CREATE INDEX found_name_items_by_item ON found_name_items (item_id);
"""

# Version 9: full-text search of messages and mail (InterfaceUpdates D20). `items_fts` holds its own
# copy of each item's text (the documents have `documents_fts`) with the item's rowid as its own, so a
# change is kept by triggers and a delete is by rowid. (An index over `items` itself is not safe: its
# key is text, so its rowids may change if the database is ever compacted.) The documents' own items
# are left out: their pages are indexed by `documents_fts`. Items already in the box are indexed now.
MIGRATION_9 = """
CREATE VIRTUAL TABLE items_fts USING fts5(
    text, item_id UNINDEXED, tokenize = 'unicode61 remove_diacritics 2'
);
CREATE TRIGGER items_indexed AFTER INSERT ON items
WHEN new.type != 'document' AND new.text IS NOT NULL AND new.text != '' BEGIN
    INSERT INTO items_fts (rowid, text, item_id) VALUES (new.rowid, new.text, new.id);
END;
CREATE TRIGGER items_unindexed AFTER DELETE ON items BEGIN
    DELETE FROM items_fts WHERE rowid = old.rowid;
END;
CREATE TRIGGER items_reindexed AFTER UPDATE OF text, type ON items BEGIN
    DELETE FROM items_fts WHERE rowid = old.rowid;
    INSERT INTO items_fts (rowid, text, item_id)
        SELECT new.rowid, new.text, new.id
        WHERE new.type != 'document' AND new.text IS NOT NULL AND new.text != '';
END;
INSERT INTO items_fts (rowid, text, item_id)
    SELECT rowid, text, id FROM items WHERE type != 'document' AND text IS NOT NULL AND text != '';
"""

# Version 10: social posts (Social, D3–D5, D16). Posts, pictures and videos are items (`post`,
# `photo`, `video`), so the dashboard, the timeline and full-text search (a caption is a post's text)
# work as for other sources; these tables hold the rest. `platform` has no CHECK so a later platform
# needs no migration. A picture is one row per platform and SHA-256 of the export's file (the same
# bytes in both platforms' exports are two pictures). Albums and connections keep the import that
# first added them, as items do, for undo.
#
# Friends and followers become found names, so `found_names.source` gains `friend` and `follower`:
# the table is rebuilt, and with it `found_name_items`, in an order that keeps every link when
# foreign keys are on (dropping a parent would cascade): the new tables are made and filled, the old
# child then the old parent are dropped, and renaming the new parent rewrites the new child's
# reference to it.
MIGRATION_10 = """
CREATE TABLE found_names_10 (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    normalized TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('author', 'filename_tag', 'photo_tag', 'video_tag',
        'handle', 'friend', 'follower')),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'matched', 'tag')),
    person_id INTEGER REFERENCES people (id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    UNIQUE (source, normalized)
);
INSERT INTO found_names_10 (id, name, normalized, source, status, person_id, created_at, decided_at)
    SELECT id, name, normalized, source, status, person_id, created_at, decided_at FROM found_names;
CREATE TABLE found_name_items_10 (
    found_name_id INTEGER NOT NULL REFERENCES found_names_10 (id) ON DELETE CASCADE,
    item_id TEXT NOT NULL REFERENCES items (id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    PRIMARY KEY (found_name_id, item_id, role)
);
INSERT INTO found_name_items_10 (found_name_id, item_id, role)
    SELECT found_name_id, item_id, role FROM found_name_items;
DROP TABLE found_name_items;
DROP TABLE found_names;
ALTER TABLE found_names_10 RENAME TO found_names;
ALTER TABLE found_name_items_10 RENAME TO found_name_items;
CREATE INDEX found_names_by_status ON found_names (status, source);
CREATE INDEX found_name_items_by_item ON found_name_items (item_id);

CREATE TABLE social_albums (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    source_id TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    folder TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('album', 'timeline', 'stories', 'archived', 'profile',
        'cover', 'posts')),
    cover_item_id TEXT REFERENCES items (id) ON DELETE SET NULL,
    modified_at TEXT,
    first_import_id INTEGER REFERENCES imports (id),
    UNIQUE (platform, source_id)
);

CREATE TABLE social_media (
    item_id TEXT PRIMARY KEY REFERENCES items (id) ON DELETE CASCADE,
    platform TEXT NOT NULL,
    source_id TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('photo', 'video')),
    path TEXT,
    album_id INTEGER REFERENCES social_albums (id) ON DELETE SET NULL,
    taken_at TEXT,
    latitude REAL,
    longitude REAL,
    width INTEGER,
    height INTEGER,
    thumbnail TEXT,
    metadata TEXT,
    UNIQUE (platform, sha256),
    UNIQUE (platform, source_id)
);
CREATE INDEX social_media_by_album ON social_media (album_id);

CREATE TABLE social_posts (
    item_id TEXT PRIMARY KEY REFERENCES items (id) ON DELETE CASCADE,
    platform TEXT NOT NULL,
    source_id TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('post', 'story', 'archived', 'checkin', 'memory')),
    title TEXT,
    place TEXT,
    latitude REAL,
    longitude REAL,
    cross_post TEXT,
    metadata TEXT,
    UNIQUE (platform, source_id)
);

CREATE TABLE social_post_media (
    post_item_id TEXT NOT NULL REFERENCES social_posts (item_id) ON DELETE CASCADE,
    media_item_id TEXT NOT NULL REFERENCES social_media (item_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    PRIMARY KEY (post_item_id, media_item_id)
);
CREATE INDEX social_post_media_by_media ON social_post_media (media_item_id);

CREATE TABLE social_connections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    name TEXT NOT NULL,
    username TEXT,
    relation TEXT NOT NULL CHECK (relation IN ('friend', 'removed_friend', 'follower',
        'following')),
    since TEXT,
    found_name_id INTEGER REFERENCES found_names (id) ON DELETE SET NULL,
    first_import_id INTEGER REFERENCES imports (id),
    UNIQUE (platform, relation, name)
);
"""

# Version 11: additive query indexes (PerfPhaseA R2). No tables or columns change, so an un-migrated
# version-10 master remains readable under `read_only=True`.
MIGRATION_11 = """
CREATE INDEX IF NOT EXISTS aliases_by_normalized ON aliases (normalized, service);
CREATE INDEX IF NOT EXISTS items_by_service ON items (service);
CREATE INDEX IF NOT EXISTS chunks_by_model ON chunks (embedding_model);
CREATE INDEX IF NOT EXISTS document_tags_by_tag ON document_tags (tag);
CREATE INDEX IF NOT EXISTS document_fields_by_field ON document_fields (field, item_id);
CREATE INDEX IF NOT EXISTS document_runs_by_stage ON document_runs (stage, item_id);
CREATE INDEX IF NOT EXISTS documents_by_status ON documents (ocr_status, ai_status, processing_status);
"""

# Version 12: the people in the box's photos (Phase1-QfotoIntegration, D9) are found names, so
# `found_names.source` gains `photo_person`. The table is made again as SQLite's own procedure has it:
# with foreign keys off (dropping it would else empty what refers to it), all of it or nothing.
MIGRATION_12 = """
PRAGMA foreign_keys = OFF;
BEGIN;
CREATE TABLE found_names_12 (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    normalized TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('author', 'filename_tag', 'photo_tag', 'video_tag',
        'handle', 'friend', 'follower', 'photo_person')),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'matched', 'tag')),
    person_id INTEGER REFERENCES people (id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    UNIQUE (source, normalized)
);
INSERT INTO found_names_12 (id, name, normalized, source, status, person_id, created_at, decided_at)
    SELECT id, name, normalized, source, status, person_id, created_at, decided_at FROM found_names;
DROP TABLE found_names;
ALTER TABLE found_names_12 RENAME TO found_names;
CREATE INDEX found_names_by_status ON found_names (status, source);
COMMIT;
PRAGMA foreign_keys = ON;
"""

# The face the owner chose for someone, kept by the photo's lasting mark and the name it has there; with
# neither, their initials are wanted. Without a row, the largest face is shown (Phase1-QfotoIntegration, D16).
MIGRATION_13 = """
CREATE TABLE faces (
    person_id INTEGER PRIMARY KEY REFERENCES people (id) ON DELETE CASCADE,
    photo TEXT,
    name TEXT,
    chosen_at TEXT NOT NULL,
    CHECK ((photo IS NULL) = (name IS NULL))
);
"""

# Version 14: the notes of Obsidian vaults (Istanbul/Obsidian, D3). A note is an item, whose text is what the search finds it by; the
# file in the box stays the original. Links are kept as they are written, with the item they lead to now, if there is one, and
# the name of the note they lead to, folded, by which identities are matched.
MIGRATION_14 = """
CREATE TABLE note_vaults (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL CHECK (kind IN ('folder', 'repository')),
    source TEXT NOT NULL,
    branch TEXT,
    source_commit TEXT,
    box_commit TEXT,
    strict INTEGER NOT NULL DEFAULT 0,
    daily TEXT NOT NULL,
    first_import_id INTEGER REFERENCES imports (id),
    last_import_id INTEGER REFERENCES imports (id),
    updated_at TEXT NOT NULL
);
CREATE TABLE notes (
    item_id TEXT PRIMARY KEY REFERENCES items (id),
    vault_id INTEGER NOT NULL REFERENCES note_vaults (id),
    path TEXT NOT NULL,
    title TEXT NOT NULL,
    aliases TEXT NOT NULL,
    properties TEXT NOT NULL,
    written_by TEXT NOT NULL CHECK (written_by IN ('property', 'name', 'commit', 'file')),
    changed_at TEXT,
    versions INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT NOT NULL,
    gone_at TEXT,
    UNIQUE (vault_id, path)
);
CREATE TABLE note_links (
    item_id TEXT NOT NULL REFERENCES items (id),
    position INTEGER NOT NULL,
    target TEXT NOT NULL,
    place TEXT NOT NULL,
    to_item_id TEXT REFERENCES items (id) ON DELETE SET NULL,
    name TEXT,
    file INTEGER NOT NULL,
    embed INTEGER NOT NULL,
    shown TEXT NOT NULL,
    around TEXT NOT NULL,
    property TEXT,
    PRIMARY KEY (item_id, position)
);
CREATE INDEX note_links_by_target ON note_links (to_item_id);
CREATE INDEX note_links_by_name ON note_links (name);
CREATE TABLE note_tags (
    item_id TEXT NOT NULL REFERENCES items (id),
    position INTEGER NOT NULL,
    tag TEXT NOT NULL,
    folded TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('text', 'property')),
    PRIMARY KEY (item_id, position)
);
CREATE INDEX note_tags_by_tag ON note_tags (folded);
"""

MIGRATIONS: list[tuple[int, str]] = [
    (1, MIGRATION_1),
    (2, MIGRATION_2),
    (3, MIGRATION_3),
    (4, MIGRATION_4),
    (5, MIGRATION_5),
    (6, MIGRATION_6),
    (7, MIGRATION_7),
    (8, MIGRATION_8),
    (9, MIGRATION_9),
    (10, MIGRATION_10),
    (11, MIGRATION_11),
    (12, MIGRATION_12),
    (13, MIGRATION_13),
    (14, MIGRATION_14),
]
CURRENT_VERSION = MIGRATIONS[-1][0]
MIN_READ_VERSION = 10


def current_version(conn: sqlite3.Connection) -> int:
    """The highest applied migration, or 0 for a new database."""
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'"
    ).fetchone()
    if not exists:
        return 0
    row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
    return int(row[0] or 0)


def apply_migrations(conn: sqlite3.Connection) -> int:
    """Apply every migration newer than the database; return the resulting version."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_version "
        "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
    )
    applied = current_version(conn)
    for version, sql in MIGRATIONS:
        if version <= applied:
            continue
        with conn:
            conn.executescript(sql)
            conn.execute(
                "INSERT INTO schema_version (version, applied_at) VALUES (?, ?)",
                (version, datetime.now(timezone.utc).isoformat()),
            )
        applied = version
    return applied
