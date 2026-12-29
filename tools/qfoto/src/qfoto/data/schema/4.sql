-- photo library schema, version 4: the clip of a Live Photo (section 5.13)

PRAGMA user_version = 4;

ALTER TABLE cx_photo ADD COLUMN live_photo_mark TEXT;  -- what a phone writes into a Live Photo and into its clip, the same in both; else NULL
ALTER TABLE cx_photo ADD COLUMN video_seconds REAL CHECK (video_seconds IS NULL OR video_seconds > 0);   -- how long a video lasts
ALTER TABLE cx_photo ADD COLUMN clip_of INTEGER REFERENCES cx_photo (photo_id) ON DELETE SET NULL;       -- the photo whose clip this video is
CREATE INDEX cx_photo_by_clip_of ON cx_photo (clip_of) WHERE clip_of IS NOT NULL;

ALTER TABLE cx_photo_status ADD COLUMN live_photo_read INTEGER NOT NULL DEFAULT 0 CHECK (live_photo_read IN (0, 1));
                                                   -- 1: the mark and the length have been looked for
