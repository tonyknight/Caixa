-- qaudio vault, version 2: a cover for artists of whom there is no photo and no album here.

ALTER TABLE cx_name ADD COLUMN cover TEXT;                 -- of an album of their own that was looked up: a picture in covers/
PRAGMA user_version = 2;
