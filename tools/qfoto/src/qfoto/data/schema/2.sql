-- cx unified photo library schema, version 2: the original fingerprint (Rules, section 6)

PRAGMA user_version = 2;

ALTER TABLE cx_photo ADD COLUMN original_sha256 TEXT
    CHECK (original_sha256 IS NULL OR length(original_sha256) = 64);
                                                   -- lowercase hex; NULL only until the file is first hashed

UPDATE cx_photo SET original_sha256 = file_sha256;

CREATE INDEX cx_photo_by_original_sha256 ON cx_photo (original_sha256);
