"""The very large library, made small: the same parts at any size."""

from __future__ import annotations

from pathlib import Path

import big_library
from PIL import Image

from qfoto.library import Library


def test_a_library_of_any_size_with_everything_the_gallery_shows(tmp_path: Path) -> None:
    big_library.build(tmp_path, photos=3000, pictures=2, workers=2)
    with Library.open(tmp_path, read_only=True) as library:
        run = library.database.execute
        assert run(
            "SELECT count(*), count(DISTINCT file_path), count(DISTINCT original_sha256) FROM cx_photo"
        ).fetchone() == (3000, 3000, 3000)
        for table in ("cx_photo_person", "cx_photo_keyword", "cx_photo_tag", "cx_face_region", "cx_smart_album",
                      "cx_album_photo", "cx_import", "cx_photo_status"):  # fmt: skip
            assert run(f"SELECT count(*) FROM {table}").fetchone()[0] > 0, table
        assert run("PRAGMA foreign_key_check").fetchall() == []
        undated, videos, placed = run(
            "SELECT sum(cx_date_taken IS NULL), sum(media_kind = 'video'), sum(cx_latitude IS NOT NULL) FROM cx_photo"
        ).fetchone()
        assert 0 < undated < 300 and 0 < videos < 300 and placed > 500
        for path, width, height in run(
            "SELECT file_path, cx_width, cx_height FROM cx_photo LIMIT 20"
        ).fetchall():
            for size, longest in (("small", 400), ("large", 1080)):
                with Image.open(library.thumbnails / size / f"{path}.jpg") as image:
                    assert max(image.size) == longest
                    assert abs(image.width / image.height - width / height) < 0.02


def test_the_same_every_time(tmp_path: Path) -> None:
    rows = []
    for name in ("a", "b"):
        big_library.build(tmp_path / name, photos=300, pictures=0, workers=1)
        with Library.open(tmp_path / name, read_only=True) as library:
            rows.append(
                library.database.execute(
                    "SELECT file_path, cx_caption, original_sha256 FROM cx_photo"
                ).fetchall()
            )
    assert rows[0] == rows[1]
