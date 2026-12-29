"""A very large vault of made-up videos, to measure with: `python tests/large_vault.py <folder> [music|home] [how many]`.

The videos of `large_library.py` are written straight into the database. The files are a few short films, linked under
every name, and the stills a few hundred plain pictures, so the vault can be opened, scanned and watched, and takes little room.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

from large_library import Moment, Song, home, music
from video_family import film, picture

from qvideo.database import now
from qvideo.index import MARK
from qvideo.vault import Vault
from qvideo.words import words

Rows = dict[str, list[tuple[object, ...]]]
COLUMNS = {
    "cx_video": "video_id file_path file_name file_type file_size_bytes file_modified_at file_sha256 film_sha256 film_bytes came_as added_at last_seen_at"
    " reader_version container picture_kind sound_kind plays length_seconds width height loudness_measured_at loudness_lufs loudest_peak_dbfs"
    " still_made_at still strip_pictures cx_title cx_date cx_time",
    "cx_name": "name_id name name_key sort_name",
    "cx_spelling": "spelling name_id uses",
    "cx_credit": "video_id role position name_id spelling",
    "cx_genre": "genre_id genre genre_key",
    "cx_video_genre": "video_id genre_id",
    "cx_tag": "tag_id tag tag_key kind said_by",
    "cx_tag_spelling": "spelling tag_id uses",
    "cx_video_tag": "video_id position tag_id spelling",
    "cx_listening": "film_sha256 added_at plays last_played_at stars",
}
FILMS = 4


def build(root: Path, purpose: str = "music", videos: int = 50_000, long: float = 4) -> Path:
    """Make the vault in `root/Video`, and give its folder. The films are `long` seconds long, whatever the page says of them when there are
    many."""
    many = videos > 5_000
    folder = root / "Video" / {"music": "Music Videos", "home": "Home Videos"}[purpose]
    films = [root / "films" / f"{number}.mp4" for number in range(FILMS)]
    for number, path in enumerate(films):
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            film(path, "avc", 40 + number, long)
    with Vault.create(folder, {"music": "entertainment", "home": "home"}[purpose]) as vault:
        fill(
            vault,
            music(videos) if purpose == "music" else home(videos),
            films,
            None if many else long,
        )
        _stills(vault, 240 if many else 12)
    return folder


def _stills(vault: Vault, many: int) -> None:
    vault.stills.mkdir(parents=True, exist_ok=True)
    made = []
    for number in range(many):
        colour = (40 + number * 37 % 180, 40 + number * 59 % 180, 40 + number * 83 % 180)
        path = vault.root.parent.parent / "pictures" / f"{number}"
        path.parent.mkdir(exist_ok=True)
        if not path.with_suffix(".s").exists():
            path.with_suffix(".s").write_bytes(picture(colour, (480, 270)))
            path.with_suffix(".l").write_bytes(picture(colour, (1280, 720)))
            path.with_suffix(".strip").write_bytes(picture(colour, (1600, 90)))
        made.append(path)
    for number, mark in vault.database.execute(
        f"SELECT video_id, substr(film_sha256, 1, {MARK}) FROM cx_video"
    ):
        for size in ("s", "l", "strip"):
            os.link(
                made[number % many].with_suffix(f".{size}"), vault.stills / f"{mark}-{size}.jpg"
            )


def fill(
    vault: Vault, all_of_them: list[Song] | list[Moment], films: list[Path], long: float | None
) -> None:
    chance, stamp = random.Random(7), now()
    rows: Rows = defaultdict(list)
    sizes = [path.stat().st_size for path in films]
    numbers: dict[str, dict[str, int]] = {"name": {}, "tag": {}, "genre": {}}
    subjects: set[str] = set()

    def number(kind: str, one: str) -> int:
        return numbers[kind].setdefault(one, len(numbers[kind]) + 1)

    for count, one in enumerate(all_of_them, 1):
        path = vault.root / one.path
        path.parent.mkdir(parents=True, exist_ok=True)
        os.link(films[count % FILMS], path)
        mark = hashlib.sha256(one.path.encode()).hexdigest()
        title = one.title if isinstance(one, Song) else None
        date = (str(one.year) if one.year else None) if isinstance(one, Song) else one.day
        time = None if isinstance(one, Song) else one.time
        rows["cx_video"].append(
            (count, one.path, path.name, "mp4", sizes[count % FILMS], stamp, mark, mark, sizes[count % FILMS], path.name, stamp, stamp, 1, "mp4", "h264", "aac",
             "yes", long or one.seconds, 160, 120, stamp, -14.0 + count % 7, -1.0, stamp, "video", 10, title, date, time)
        )  # fmt: skip
        if isinstance(one, Song):
            for role, name in (("artist", one.artist), ("guest", one.guest)):
                if name:
                    rows["cx_credit"].append((count, role, 1, number("name", name), name))
            if one.genre:
                rows["cx_video_genre"].append((count, number("genre", one.genre)))
            played = int(chance.paretovariate(0.9)) - 1 if count % 4 else 0
            last = f"{2025 - int(chance.expovariate(0.4))}-{chance.randint(1, 12):02}-{chance.randint(1, 28):02}T20:15:00Z"
            rows["cx_listening"].append((mark, None, min(played, 400), last if played else None, count % 6 or None if count % 7 == 0 else None))  # fmt: skip
        else:
            subjects.update(one.subjects)
            for position, tag in enumerate((*one.people, *one.subjects), 1):
                rows["cx_video_tag"].append((count, position, number("tag", tag), tag))
    for name, one_of in numbers["name"].items():
        sort = f"{name[4:]}, The" if name.startswith("The ") else name
        rows["cx_name"].append((one_of, name, words(name.removeprefix("The ")).replace(" ", ""), sort))  # fmt: skip
        rows["cx_spelling"].append((name, one_of, 1))
    for genre, one_of in numbers["genre"].items():
        rows["cx_genre"].append((one_of, genre, words(genre)))
    for tag, one_of in numbers["tag"].items():
        # (every tenth has no answer yet)
        kind = None if one_of % 10 == 0 else "subject" if tag in subjects else "person"
        rows["cx_tag"].append((one_of, tag, words(tag).replace(" ", ""), kind, kind and "owner"))
        rows["cx_tag_spelling"].append((tag, one_of, 1))
    put(vault.database, rows)


def put(database: sqlite3.Connection, rows: Rows) -> None:
    """Write the rows, each table before those that speak of it."""
    with database:
        for table in ("cx_name", "cx_genre", "cx_tag", "cx_video", *COLUMNS):
            if many := rows.pop(table, None):
                names = COLUMNS[table].split()
                database.executemany(f"INSERT INTO {table} ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})", many)  # fmt: skip


if __name__ == "__main__":
    from qvideo import index

    purposes = sys.argv[2:3] or ["music", "home"]
    for purpose in purposes:
        with Vault.open(
            build(Path(sys.argv[1]), purpose, int((sys.argv[3:4] or ["50000"])[0]))
        ) as made:
            index.write(made)
            print(json.dumps(str(made.root)))
